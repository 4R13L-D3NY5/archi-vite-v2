"""Tests for Ola 3 enterprise adapters: HMAC webhooks, SharePoint, IMAP email, SSO."""

from pathlib import Path
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.application.ports import EmailAttachmentItem
from app.application.use_cases.enterprise import (
    CreateWebhookCommand,
    CreateWebhookUseCase,
    DispatchWebhookEventUseCase,
    IngestEmailAttachmentsUseCase,
)
from app.domain.entities import DocumentSource, IntegrationConnection, Role
from app.infrastructure.ai.queue import InMemoryJobQueue
from app.infrastructure.api.main import (
    app,
    get_audit_repo,
    get_document_repo,
    get_email_ingest,
    get_job_queue,
    get_sso_provider,
    get_storage,
    get_tenant_repo,
    get_user_repo,
    get_webhook_dispatcher,
    get_webhook_repo,
)
from app.infrastructure.dms.sharepoint_adapter import SharePointGraphAdapter
from app.infrastructure.persistence.in_memory import (
    InMemoryAuditRepository,
    InMemoryDocumentRepository,
    InMemoryTenantRepository,
    InMemoryUserRepository,
    InMemoryWebhookRepository,
)
from app.infrastructure.security.sso_adapters import OidcSsoProvider
from app.infrastructure.storage.local_storage import LocalStorageAdapter
from app.infrastructure.webhooks.hmac_dispatcher import (
    HmacWebhookDispatcher,
    sign_webhook_payload,
)


def test_hmac_webhook_signature_and_dispatch() -> None:
    captured_headers: dict[str, str] = {}
    captured_body = b""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        captured_headers.update(dict(request.headers))
        captured_body = request.content
        return httpx.Response(200, text="accepted")

    repo = InMemoryWebhookRepository()
    tenant_id = uuid4()
    sub = CreateWebhookUseCase(repo).execute(
        CreateWebhookCommand(
            tenant_id=tenant_id,
            actor_user_id=uuid4(),
            actor_role=Role.ADMIN,
            url="https://hooks.example.com/archivite",
            secret="whsec_test_123",
            events=["document.uploaded"],
        )
    )

    dispatcher = HmacWebhookDispatcher(
        http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    deliveries = DispatchWebhookEventUseCase(repo, dispatcher).execute(
        tenant_id=tenant_id,
        event="document.uploaded",
        payload={"title": "contrato.pdf"},
    )
    assert len(deliveries) == 1
    assert deliveries[0].success is True
    assert deliveries[0].subscription_id == sub.id
    assert captured_headers["x-archivite-signature"] == sign_webhook_payload(
        "whsec_test_123", captured_body
    )


def test_sharepoint_graph_adapter_delta_and_download() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/root/delta"):
            return httpx.Response(
                200,
                json={
                    "@odata.deltaLink": "https://graph.microsoft.com/v1.0/delta?token=abc",
                    "value": [
                        {"id": "dir-1", "name": "Carpeta", "folder": {}},
                        {
                            "id": "sp-1",
                            "name": "acta_2026.pdf",
                            "size": 14,
                            "file": {"mimeType": "application/pdf"},
                        },
                    ],
                },
            )
        if request.url.path.endswith("/items/sp-1/content"):
            return httpx.Response(200, content=b"%PDF-sharepoint")
        return httpx.Response(404)

    adapter = SharePointGraphAdapter(
        http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    conn = IntegrationConnection(
        tenant_id=uuid4(),
        provider=DocumentSource.SHAREPOINT,
        access_token="ms-graph-token",
        base_url="site-legal-01",
    )
    items, next_cursor = adapter.list_changes(conn)
    assert len(items) == 1
    assert items[0].title == "acta_2026.pdf"
    assert items[0].source == DocumentSource.SHAREPOINT
    assert "token=abc" in (next_cursor or "")
    assert adapter.download_content(conn, "sp-1") == b"%PDF-sharepoint"


class _FakeEmailIngest:
    def fetch_unread_attachments(
        self, host: str, port: int, username: str, password: str
    ) -> list[EmailAttachmentItem]:
        return [
            EmailAttachmentItem(
                filename="factura_email.pdf",
                mime_type="application/pdf",
                content=b"%PDF-email-invoice",
            )
        ]


def test_email_ingest_and_sso_callback_http(tmp_path: Path) -> None:
    tenant_repo = InMemoryTenantRepository()
    user_repo = InMemoryUserRepository()
    doc_repo = InMemoryDocumentRepository()
    audit_repo = InMemoryAuditRepository()
    webhook_repo = InMemoryWebhookRepository()
    storage = LocalStorageAdapter(tmp_path)
    queue = InMemoryJobQueue()

    def sso_handler(request: httpx.Request) -> httpx.Response:
        if "token" in str(request.url):
            return httpx.Response(200, json={"access_token": "oidc-tok"})
        return httpx.Response(200, json={"email": "admin@omega.com"})

    app.dependency_overrides[get_tenant_repo] = lambda: tenant_repo
    app.dependency_overrides[get_user_repo] = lambda: user_repo
    app.dependency_overrides[get_document_repo] = lambda: doc_repo
    app.dependency_overrides[get_audit_repo] = lambda: audit_repo
    app.dependency_overrides[get_webhook_repo] = lambda: webhook_repo
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_queue] = lambda: queue
    app.dependency_overrides[get_email_ingest] = lambda: _FakeEmailIngest()
    app.dependency_overrides[get_sso_provider] = lambda: OidcSsoProvider(
        http_client=httpx.Client(transport=httpx.MockTransport(sso_handler))
    )

    client = TestClient(app)
    try:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "tenant_name": "Omega SA",
                "tenant_slug": "omega",
                "admin_email": "admin@omega.com",
                "admin_password": "strong-password-123",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Email ingest endpoint
        ingest = client.post(
            "/api/v1/ingest/email/sync",
            headers=headers,
            json={"host": "imap.gmail.com", "username": "facturas@omega.com", "password": "app-pw"},
        )
        assert ingest.status_code == 200
        assert ingest.json()[0]["title"] == "factura_email.pdf"
        assert ingest.json()[0]["source"] == "email"
        assert len(queue.jobs) == 1

        # SSO callback issues JWT for provisioned tenant user
        sso_resp = client.post(
            "/api/v1/auth/sso/google/callback",
            json={
                "tenant_slug": "omega",
                "code": "auth-code-123",
                "redirect_uri": "http://localhost:5174/callback",
            },
        )
        assert sso_resp.status_code == 200
        assert sso_resp.json()["role"] == "admin"
    finally:
        app.dependency_overrides.clear()

"""Tests for pyHanko PAdES PDF digital signatures and signature-gated workflow states."""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.application.use_cases.workflow import (
    CreateStateCommand,
    CreateWorkflowCommand,
    CreateWorkflowStateUseCase,
    CreateWorkflowUseCase,
    TransitionDocumentStateUseCase,
)
from app.domain.entities import Role
from app.infrastructure.ai.queue import InMemoryJobQueue
from app.infrastructure.api.main import (
    app,
    get_audit_repo,
    get_document_repo,
    get_folder_repo,
    get_job_queue,
    get_storage,
    get_tenant_repo,
    get_user_repo,
    get_webhook_repo,
    get_workflow_repo,
)
from app.infrastructure.persistence.in_memory import (
    InMemoryAuditRepository,
    InMemoryDocumentRepository,
    InMemoryFolderRepository,
    InMemoryTenantRepository,
    InMemoryUserRepository,
    InMemoryWebhookRepository,
    InMemoryWorkflowRepository,
)
from app.infrastructure.storage.local_storage import LocalStorageAdapter


def _valid_minimal_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_pades_sign_pdf_and_workflow_signature_gate(tmp_path: Path) -> None:
    tenant_repo = InMemoryTenantRepository()
    user_repo = InMemoryUserRepository()
    folder_repo = InMemoryFolderRepository()
    doc_repo = InMemoryDocumentRepository()
    audit_repo = InMemoryAuditRepository()
    wf_repo = InMemoryWorkflowRepository()
    webhook_repo = InMemoryWebhookRepository()
    storage = LocalStorageAdapter(tmp_path)

    app.dependency_overrides[get_tenant_repo] = lambda: tenant_repo
    app.dependency_overrides[get_user_repo] = lambda: user_repo
    app.dependency_overrides[get_folder_repo] = lambda: folder_repo
    app.dependency_overrides[get_document_repo] = lambda: doc_repo
    app.dependency_overrides[get_audit_repo] = lambda: audit_repo
    app.dependency_overrides[get_workflow_repo] = lambda: wf_repo
    app.dependency_overrides[get_webhook_repo] = lambda: webhook_repo
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_queue] = lambda: InMemoryJobQueue()

    client = TestClient(app)
    try:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "tenant_name": "Firma SA",
                "tenant_slug": "firma",
                "admin_email": "legal@firma.com",
                "admin_password": "strong-password-123",
            },
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        wf = client.post(
            "/api/v1/workflows",
            headers=headers,
            json={"name": "Contratos Firmados", "is_active": True},
        ).json()
        signed_state = client.post(
            "/api/v1/workflow/states",
            headers=headers,
            json={
                "workflow_id": wf["id"],
                "name": "Firmado Legal",
                "sequence": 1,
                "requires_signature": True,
            },
        ).json()

        upload = client.post(
            "/api/v1/documents",
            headers=headers,
            files={"file": ("contrato.pdf", _valid_minimal_pdf(), "application/pdf")},
        )
        assert upload.status_code == 201
        doc_id = upload.json()["id"]

        # Unsigned document cannot transition to requires_signature state
        blocked = client.post(
            f"/api/v1/documents/{doc_id}/state",
            headers=headers,
            json={"state_id": signed_state["id"]},
        )
        assert blocked.status_code == 422

        # Sign PDF with pyHanko PAdES
        signed = client.post(
            f"/api/v1/documents/{doc_id}/sign",
            headers=headers,
            json={"reason": "Aprobación Gerencia Legal"},
        )
        assert signed.status_code == 200
        body = signed.json()
        assert len(body["content_sha256"]) == 64
        assert body["signed_at"] is not None

        # Verify embedded PKCS#7 / ByteRange inside stored PDF bytes
        stored_bytes = storage.get_object(
            doc_repo.get_by_id(reg.json()["tenant_id"] if isinstance(reg.json()["tenant_id"], str) else uuid4(), doc_id)  # type: ignore[arg-type]
            and ""
        ) if False else None
        raw_signed = client.get(f"/api/v1/documents/{doc_id}/content", headers=headers).content
        assert b"/ByteRange" in raw_signed

        # Now transition to signature-gated state succeeds
        ok_state = client.post(
            f"/api/v1/documents/{doc_id}/state",
            headers=headers,
            json={"state_id": signed_state["id"]},
        )
        assert ok_state.status_code == 200
    finally:
        app.dependency_overrides.clear()

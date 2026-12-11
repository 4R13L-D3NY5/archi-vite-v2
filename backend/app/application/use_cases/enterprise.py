"""Enterprise integration use cases: HMAC webhooks and Email-to-DMS ingestion."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from app.application.ports import (
    AuditRepositoryPort,
    DocumentRepositoryPort,
    EmailIngestPort,
    JobQueuePort,
    StoragePort,
    WebhookDispatcherPort,
    WebhookRepositoryPort,
)
from app.domain.entities import (
    AuditLog,
    Document,
    DocumentSource,
    Role,
    WebhookDelivery,
    WebhookSubscription,
)
from app.domain.exceptions import UnauthorizedActionError


@dataclass(frozen=True)
class CreateWebhookCommand:
    tenant_id: UUID
    actor_user_id: UUID
    actor_role: Role
    url: str
    secret: str
    events: list[str]


class CreateWebhookUseCase:
    """Register an outbound webhook endpoint for a tenant (ADMIN only)."""

    def __init__(
        self,
        webhook_repo: WebhookRepositoryPort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._webhook_repo = webhook_repo
        self._audit_repo = audit_repo

    def execute(self, command: CreateWebhookCommand) -> WebhookSubscription:
        if command.actor_role != Role.ADMIN:
            raise UnauthorizedActionError("Only ADMIN users can register webhooks.")

        events = [e.strip() for e in command.events if e.strip()] or ["*"]
        saved = self._webhook_repo.save_subscription(
            WebhookSubscription(
                tenant_id=command.tenant_id,
                url=command.url.strip(),
                secret=command.secret,
                events=events,
            )
        )
        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=command.tenant_id,
                    actor_user_id=command.actor_user_id,
                    action="webhook.created",
                    resource_type="webhook",
                    resource_id=saved.id,
                )
            )
        return saved


class DispatchWebhookEventUseCase:
    """Emit signed webhook notifications to matching active tenant subscriptions."""

    def __init__(
        self,
        webhook_repo: WebhookRepositoryPort,
        dispatcher: WebhookDispatcherPort,
    ) -> None:
        self._webhook_repo = webhook_repo
        self._dispatcher = dispatcher

    def execute(
        self, tenant_id: UUID, event: str, payload: dict[str, Any]
    ) -> list[WebhookDelivery]:
        subs = self._webhook_repo.list_subscriptions(tenant_id)
        deliveries: list[WebhookDelivery] = []
        for sub in subs:
            if not sub.is_active:
                continue
            if "*" not in sub.events and event not in sub.events:
                continue
            delivery = self._dispatcher.dispatch(sub, event, payload)
            deliveries.append(self._webhook_repo.record_delivery(delivery))
        return deliveries


class IngestEmailAttachmentsUseCase:
    """Fetch unread email attachments and store them as tenant documents."""

    _ALLOWED_ROLES = {Role.ADMIN, Role.EDITOR}

    def __init__(
        self,
        email_ingest: EmailIngestPort,
        document_repo: DocumentRepositoryPort,
        storage: StoragePort,
        job_queue: JobQueuePort | None = None,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._email_ingest = email_ingest
        self._document_repo = document_repo
        self._storage = storage
        self._job_queue = job_queue
        self._audit_repo = audit_repo

    def execute(
        self,
        tenant_id: UUID,
        actor_user_id: UUID,
        actor_role: Role,
        host: str,
        port: int,
        username: str,
        password: str,
        folder_id: UUID | None = None,
    ) -> list[Document]:
        if actor_role not in self._ALLOWED_ROLES:
            raise UnauthorizedActionError("Insufficient permissions for email ingestion.")

        attachments = self._email_ingest.fetch_unread_attachments(
            host=host, port=port, username=username, password=password
        )
        created: list[Document] = []
        for item in attachments:
            doc_id = uuid4()
            storage_key = f"{tenant_id}/email/{doc_id}/{item.filename}"
            persisted_key = self._storage.put_object(
                storage_key, item.content, item.mime_type
            )
            saved = self._document_repo.save(
                Document(
                    id=doc_id,
                    tenant_id=tenant_id,
                    folder_id=folder_id,
                    title=item.filename,
                    mime_type=item.mime_type,
                    storage_key=persisted_key,
                    size_bytes=len(item.content),
                    source=DocumentSource.EMAIL,
                )
            )
            created.append(saved)
            if self._job_queue is not None:
                self._job_queue.enqueue_document_indexing(tenant_id, saved.id)
            if self._audit_repo is not None:
                self._audit_repo.record(
                    AuditLog(
                        tenant_id=tenant_id,
                        actor_user_id=actor_user_id,
                        action="email.ingested",
                        resource_type="document",
                        resource_id=saved.id,
                    )
                )
        return created

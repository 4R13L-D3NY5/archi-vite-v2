"""Digital signature use case for PDF documents."""

from datetime import datetime, timezone
from uuid import UUID

from app.application.ports import (
    AuditRepositoryPort,
    DocumentRepositoryPort,
    SignaturePort,
    StoragePort,
)
from app.domain.entities import AuditLog, Document, Role
from app.domain.exceptions import (
    EntityNotFoundError,
    UnauthorizedActionError,
    ValidationError,
)


class SignDocumentUseCase:
    """Sign a stored PDF via SignaturePort and persist SHA-256 + timestamp."""

    _ALLOWED_ROLES = {Role.ADMIN, Role.EDITOR}

    def __init__(
        self,
        document_repo: DocumentRepositoryPort,
        storage: StoragePort,
        signer: SignaturePort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._document_repo = document_repo
        self._storage = storage
        self._signer = signer
        self._audit_repo = audit_repo

    def execute(
        self,
        tenant_id: UUID,
        actor_user_id: UUID,
        actor_role: Role,
        signer_email: str,
        document_id: UUID,
        reason: str = "Approved in archi-vite-v2",
    ) -> Document:
        if actor_role not in self._ALLOWED_ROLES:
            raise UnauthorizedActionError("Insufficient permissions to sign documents.")

        doc = self._document_repo.get_by_id(tenant_id, document_id)
        if doc is None:
            raise EntityNotFoundError("Document not found.")
        if doc.mime_type.lower() != "application/pdf":
            raise ValidationError("Only PDF documents can be digitally signed.")

        pdf_bytes = self._storage.get_object(doc.storage_key)
        result = self._signer.sign_pdf(
            pdf_bytes=pdf_bytes, signer_email=signer_email, reason=reason
        )

        signed_key = self._storage.put_object(
            doc.storage_key, result.signed_pdf_bytes, "application/pdf"
        )
        doc.storage_key = signed_key
        doc.size_bytes = len(result.signed_pdf_bytes)
        doc.content_sha256 = result.content_sha256
        doc.signed_at = result.signed_at
        doc.updated_at = datetime.now(timezone.utc)
        saved = self._document_repo.save(doc)

        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=tenant_id,
                    actor_user_id=actor_user_id,
                    action="document.signed",
                    resource_type="document",
                    resource_id=saved.id,
                )
            )
        return saved

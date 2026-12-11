"""Application ports defining boundaries between use cases and infrastructure."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from app.domain.entities import (
    AuditLog,
    BackupRecord,
    Document,
    DocumentChunk,
    DocumentSource,
    Folder,
    IntegrationConnection,
    Role,
    SavedView,
    SearchResult,
    Tenant,
    User,
    WebhookDelivery,
    WebhookSubscription,
    Workflow,
    WorkflowState,
    WorkflowTransition,
)


@dataclass(frozen=True)
class ExternalDocumentItem:
    """Normalized metadata returned by external DMS/cloud connectors."""

    external_id: str
    title: str
    mime_type: str
    size_bytes: int
    source: DocumentSource


@dataclass(frozen=True)
class TokenPayload:
    """Authenticated actor claims extracted from an access token."""

    user_id: UUID
    tenant_id: UUID
    role: Role


class TenantRepositoryPort(Protocol):
    """Persistence contract for tenants."""

    def save(self, tenant: Tenant) -> Tenant:
        """Persist a tenant."""

    def get_by_slug(self, slug: str) -> Tenant | None:
        """Fetch a tenant by unique slug."""

    def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        """Fetch a tenant by ID."""


class UserRepositoryPort(Protocol):
    """Persistence contract for tenant-scoped users."""

    def save(self, user: User) -> User:
        """Persist a user."""

    def get_by_email(self, tenant_id: UUID, email: str) -> User | None:
        """Fetch a user by email within a tenant."""

    def get_by_id(self, tenant_id: UUID, user_id: UUID) -> User | None:
        """Fetch a user by ID within a tenant."""

    def list_by_tenant(self, tenant_id: UUID) -> list[User]:
        """List all users belonging to a tenant."""


class AuditRepositoryPort(Protocol):
    """Persistence contract for immutable audit logs."""

    def record(self, entry: AuditLog) -> AuditLog:
        """Persist an audit log entry."""

    def list_by_tenant(self, tenant_id: UUID, limit: int = 50) -> list[AuditLog]:
        """List recent audit entries for a tenant."""


class PasswordHasherPort(Protocol):
    """Password hashing and verification contract."""

    def hash(self, plain_password: str) -> str:
        """Hash a plain-text password."""

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """Verify a plain-text password against a stored hash."""


class TokenServicePort(Protocol):
    """Access token issuance and verification contract."""

    def create_access_token(self, user: User) -> str:
        """Issue a signed access token for an authenticated user."""

    def decode_access_token(self, token: str) -> TokenPayload:
        """Validate and decode an access token."""


class DocumentRepositoryPort(Protocol):
    """Persistence contract for tenant-scoped documents."""

    def save(self, document: Document) -> Document:
        """Persist a new or updated document."""

    def get_by_id(self, tenant_id: UUID, document_id: UUID) -> Document | None:
        """Fetch a document scoped to a tenant."""

    def list_by_tenant(
        self, tenant_id: UUID, folder_id: UUID | None = None
    ) -> list[Document]:
        """List all documents belonging to a tenant, optionally filtered by folder."""


class FolderRepositoryPort(Protocol):
    """Persistence contract for tenant-scoped folders."""

    def save(self, folder: Folder) -> Folder:
        """Persist a folder."""

    def get_by_id(self, tenant_id: UUID, folder_id: UUID) -> Folder | None:
        """Fetch a folder scoped to a tenant."""

    def list_by_tenant(self, tenant_id: UUID) -> list[Folder]:
        """List all folders belonging to a tenant."""


class StoragePort(Protocol):
    """Binary object storage contract (local disk, S3, GCS, etc.)."""

    def put_object(self, storage_key: str, content: bytes, mime_type: str) -> str:
        """Store raw bytes and return the canonical storage key."""

    def get_object(self, storage_key: str) -> bytes:
        """Retrieve raw bytes by storage key."""

    def delete_object(self, storage_key: str) -> None:
        """Remove an object from storage."""


class IntegrationRepositoryPort(Protocol):
    """Persistence contract for external DMS connections."""

    def save(self, connection: IntegrationConnection) -> IntegrationConnection:
        """Persist or update an integration connection."""

    def get_by_provider(
        self, tenant_id: UUID, provider: DocumentSource
    ) -> IntegrationConnection | None:
        """Fetch an active integration for a tenant and provider."""

    def list_by_tenant(self, tenant_id: UUID) -> list[IntegrationConnection]:
        """List all integrations configured for a tenant."""


class DmsProviderPort(Protocol):
    """Connector contract for external DMS providers (Google Drive, WebDAV, etc.)."""

    def list_changes(
        self, connection: IntegrationConnection, cursor: str | None = None
    ) -> tuple[list[ExternalDocumentItem], str | None]:
        """Fetch incremental changes from an external DMS and return the next cursor."""

    def download_content(
        self, connection: IntegrationConnection, external_id: str
    ) -> bytes:
        """Download binary content for an external document."""


class TextExtractorPort(Protocol):
    """Extract plain text from binary documents (PDF, text, JSON, etc.)."""

    def extract_text(self, content: bytes, mime_type: str) -> str:
        """Return extracted text content."""


class EmbeddingPort(Protocol):
    """Generate fixed-dimension vector embeddings for text inputs."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input text."""


class VectorStorePort(Protocol):
    """Tenant-scoped vector storage and similarity search contract."""

    def upsert_chunks(
        self, tenant_id: UUID, document_id: UUID, chunks: list[DocumentChunk]
    ) -> None:
        """Replace indexed chunks for a document within a tenant."""

    def search(
        self, tenant_id: UUID, query_embedding: list[float], limit: int = 5
    ) -> list[SearchResult]:
        """Return top-k matching chunks strictly scoped to tenant_id."""


class JobQueuePort(Protocol):
    """Background job queue contract for asynchronous AI processing."""

    def enqueue_document_indexing(self, tenant_id: UUID, document_id: UUID) -> str:
        """Enqueue a document indexing job and return a job identifier."""


class WorkflowRepositoryPort(Protocol):
    """Persistence contract for tenant-scoped workflows, states, and transitions."""

    def save_workflow(self, workflow: Workflow) -> Workflow:
        """Persist or update a workflow."""

    def list_workflows(
        self, tenant_id: UUID, only_active: bool = False
    ) -> list[Workflow]:
        """List workflows for a tenant."""

    def get_workflow(self, tenant_id: UUID, workflow_id: UUID) -> Workflow | None:
        """Fetch a workflow scoped to tenant_id."""

    def save_state(self, state: WorkflowState) -> WorkflowState:
        """Persist a workflow state."""

    def list_states(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowState]:
        """List workflow states for a tenant, optionally filtered by workflow_id."""

    def save_transition(self, transition: WorkflowTransition) -> WorkflowTransition:
        """Persist an allowed state transition."""

    def list_transitions(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowTransition]:
        """List workflow transitions for a tenant, optionally filtered by workflow_id."""


class BackupRepositoryPort(Protocol):
    """Persistence contract for tenant backup records."""

    def save(self, record: BackupRecord) -> BackupRecord:
        """Persist a backup record."""

    def list_by_tenant(self, tenant_id: UUID) -> list[BackupRecord]:
        """List backups for a tenant."""


class SavedViewRepositoryPort(Protocol):
    """Persistence contract for user-scoped saved workspace views."""

    def save(self, view: SavedView) -> SavedView:
        """Persist a saved view."""

    def list_by_user(self, tenant_id: UUID, user_id: UUID) -> list[SavedView]:
        """List saved views for a user within a tenant."""

    def delete(self, tenant_id: UUID, user_id: UUID, view_id: UUID) -> bool:
        """Delete a saved view owned by user_id."""


class SecretCipherPort(Protocol):
    """Symmetric encryption contract for secrets stored at rest."""

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plain-text secret for persistence."""

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a persisted secret."""


class LlmPort(Protocol):
    """LLM provider contract for document classification, metadata extraction, and RAG."""

    def analyze_document(self, title: str, text: str) -> dict[str, Any]:
        """Extract category, summary, and structured entities from document text."""

    def synthesize_answer(self, query: str, passages: list[SearchResult]) -> str:
        """Synthesize a grounded answer from retrieved semantic passages."""


@dataclass(frozen=True)
class EmailAttachmentItem:
    """Extracted email attachment ready for DMS ingestion."""

    filename: str
    mime_type: str
    content: bytes


class WebhookRepositoryPort(Protocol):
    """Persistence contract for outbound webhook subscriptions and deliveries."""

    def save_subscription(self, sub: WebhookSubscription) -> WebhookSubscription:
        """Persist a webhook subscription."""

    def list_subscriptions(self, tenant_id: UUID) -> list[WebhookSubscription]:
        """List webhook subscriptions for a tenant."""

    def record_delivery(self, delivery: WebhookDelivery) -> WebhookDelivery:
        """Persist a webhook delivery attempt."""

    def list_deliveries(self, tenant_id: UUID, limit: int = 50) -> list[WebhookDelivery]:
        """List recent webhook delivery attempts."""


class WebhookDispatcherPort(Protocol):
    """Outbound HTTP webhook delivery contract."""

    def dispatch(
        self, subscription: WebhookSubscription, event: str, payload: dict[str, Any]
    ) -> WebhookDelivery:
        """Sign and POST event payload to subscription.url."""


class EmailIngestPort(Protocol):
    """IMAP / email attachment ingestion contract."""

    def fetch_unread_attachments(
        self, host: str, port: int, username: str, password: str
    ) -> list[EmailAttachmentItem]:
        """Fetch unread message attachments from an email inbox."""


@dataclass(frozen=True)
class SignatureResult:
    """Cryptographic PDF signature output."""

    signed_pdf_bytes: bytes
    content_sha256: str
    signer_label: str
    signed_at: datetime


class SignaturePort(Protocol):
    """Digital signature contract (pyHanko PAdES local or DocuSign cloud)."""

    def sign_pdf(
        self, pdf_bytes: bytes, signer_email: str, reason: str
    ) -> SignatureResult:
        """Apply a cryptographic signature to a PDF document."""

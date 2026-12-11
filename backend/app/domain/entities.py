"""Pure domain entities and value objects for archi-vite-v2."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from app.domain.exceptions import ValidationError


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, Enum):
    """Tenant-scoped RBAC roles."""

    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class DocumentSource(str, Enum):
    """Origin provider for a managed document."""

    LOCAL = "local"
    GOOGLE_DRIVE = "google_drive"
    SHAREPOINT = "sharepoint"
    EXTERNAL_DMS = "external_dms"
    EMAIL = "email"


@dataclass(frozen=True)
class Tenant:
    """Organization workspace isolating data, connectors, and quotas."""

    name: str
    slug: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("Tenant name cannot be empty.")
        if not self.slug.strip():
            raise ValidationError("Tenant slug cannot be empty.")


@dataclass(frozen=True)
class User:
    """Actor belonging to a tenant with an assigned role."""

    tenant_id: UUID
    email: str
    password_hash: str = ""
    role: Role = Role.VIEWER
    id: UUID = field(default_factory=uuid4)
    is_active: bool = True
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if "@" not in self.email:
            raise ValidationError("User email must be valid.")


@dataclass(frozen=True)
class AuditLog:
    """Immutable audit trail entry for tenant-scoped actions."""

    tenant_id: UUID
    actor_user_id: UUID
    action: str
    resource_type: str
    resource_id: UUID
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class IntegrationConnection:
    """Tenant-scoped configuration and sync cursor for an external DMS provider."""

    tenant_id: UUID
    provider: DocumentSource
    access_token: str
    base_url: str | None = None
    refresh_token: str | None = None
    sync_cursor: str | None = None
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if self.provider == DocumentSource.LOCAL:
            raise ValidationError("Integration provider cannot be 'local'.")
        if not self.access_token.strip():
            raise ValidationError("Integration access_token cannot be empty.")


@dataclass(frozen=True)
class DocumentChunk:
    """Indexed text chunk and vector embedding belonging to a tenant document."""

    tenant_id: UUID
    document_id: UUID
    chunk_index: int
    content: str
    embedding: list[float]
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(frozen=True)
class SearchResult:
    """Semantic search match returned by RAG retrieval."""

    document_id: UUID
    document_title: str
    chunk_index: int
    content: str
    score: float


@dataclass
class Workflow:
    """Named lifecycle workflow; multiple workflows can be active per tenant."""

    tenant_id: UUID
    name: str
    description: str | None = None
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("Workflow name cannot be empty.")


@dataclass(frozen=True)
class WorkflowState:
    """Tenant-scoped lifecycle state belonging to a specific workflow."""

    tenant_id: UUID
    workflow_id: UUID
    name: str
    color: str = "#a855f7"
    sequence: int = 1
    applies_to: str = "both"
    requires_signature: bool = False
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("Workflow state name cannot be empty.")


@dataclass(frozen=True)
class WorkflowTransition:
    """Allowed directed transition between two states within a workflow."""

    tenant_id: UUID
    workflow_id: UUID
    from_state_id: UUID
    to_state_id: UUID
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(frozen=True)
class BackupRecord:
    """Tenant backup snapshot metadata."""

    tenant_id: UUID
    backup_type: str
    storage_key: str
    size_bytes: int
    status: str = "completed"
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(frozen=True)
class SavedView:
    """User-scoped saved workspace configuration (tree mode, filters, collapsed nodes)."""

    tenant_id: UUID
    user_id: UUID
    name: str
    config_json: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("Saved view name cannot be empty.")


@dataclass(frozen=True)
class WebhookSubscription:
    """Tenant-scoped outbound webhook endpoint signed with HMAC-SHA256."""

    tenant_id: UUID
    url: str
    secret: str
    events: list[str]
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.url.startswith(("http://", "https://")):
            raise ValidationError("Webhook URL must start with http:// or https://.")
        if not self.secret.strip():
            raise ValidationError("Webhook secret cannot be empty.")


@dataclass(frozen=True)
class WebhookDelivery:
    """Delivery audit record for an outbound webhook attempt."""

    tenant_id: UUID
    subscription_id: UUID
    event: str
    status_code: int
    success: bool
    response_body: str = ""
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class Folder:
    """Hierarchical container for documents inside a tenant."""

    tenant_id: UUID
    name: str
    parent_id: UUID | None = None
    abbreviation: str | None = None
    is_physical_location: bool = False
    retention_months: int | None = None
    workflow_id: UUID | None = None
    state_id: UUID | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("Folder name cannot be empty.")


@dataclass
class Document:
    """Core document metadata independent of physical storage or external DMS."""

    tenant_id: UUID
    title: str
    mime_type: str
    storage_key: str
    size_bytes: int
    source: DocumentSource = DocumentSource.LOCAL
    external_id: str | None = None
    folder_id: UUID | None = None
    workflow_id: UUID | None = None
    state_id: UUID | None = None
    retention_months: int | None = None
    physical_location: str | None = None
    ai_metadata: dict[str, Any] | None = None
    content_sha256: str | None = None
    signed_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValidationError("Document title cannot be empty.")
        if not self.storage_key.strip():
            raise ValidationError("Document storage_key cannot be empty.")
        if self.size_bytes < 0:
            raise ValidationError("Document size_bytes cannot be negative.")

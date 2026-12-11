"""In-memory repository adapters for unit tests."""

import math
from uuid import UUID

from app.domain.entities import (
    AuditLog,
    BackupRecord,
    Document,
    DocumentChunk,
    DocumentSource,
    Folder,
    IntegrationConnection,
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


class InMemoryTenantRepository:
    """In-memory store for Tenant entities."""

    def __init__(self) -> None:
        self._by_id: dict[UUID, Tenant] = {}

    def save(self, tenant: Tenant) -> Tenant:
        self._by_id[tenant.id] = tenant
        return tenant

    def get_by_slug(self, slug: str) -> Tenant | None:
        for tenant in self._by_id.values():
            if tenant.slug == slug:
                return tenant
        return None

    def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        return self._by_id.get(tenant_id)


class InMemoryUserRepository:
    """In-memory store for User entities."""

    def __init__(self) -> None:
        self._by_id: dict[UUID, User] = {}

    def save(self, user: User) -> User:
        self._by_id[user.id] = user
        return user

    def get_by_email(self, tenant_id: UUID, email: str) -> User | None:
        for user in self._by_id.values():
            if user.tenant_id == tenant_id and user.email == email:
                return user
        return None

    def get_by_id(self, tenant_id: UUID, user_id: UUID) -> User | None:
        user = self._by_id.get(user_id)
        if user is None or user.tenant_id != tenant_id:
            return None
        return user

    def list_by_tenant(self, tenant_id: UUID) -> list[User]:
        return [u for u in self._by_id.values() if u.tenant_id == tenant_id]


class InMemoryDocumentRepository:
    """In-memory store for Document entities."""

    def __init__(self) -> None:
        self._items: dict[UUID, Document] = {}

    def save(self, document: Document) -> Document:
        self._items[document.id] = document
        return document

    def get_by_id(self, tenant_id: UUID, document_id: UUID) -> Document | None:
        doc = self._items.get(document_id)
        if doc is None or doc.tenant_id != tenant_id:
            return None
        return doc

    def list_by_tenant(
        self, tenant_id: UUID, folder_id: UUID | None = None
    ) -> list[Document]:
        return [
            doc
            for doc in self._items.values()
            if doc.tenant_id == tenant_id
            and (folder_id is None or doc.folder_id == folder_id)
        ]


class InMemoryFolderRepository:
    """In-memory store for Folder entities."""

    def __init__(self) -> None:
        self._items: dict[UUID, Folder] = {}

    def save(self, folder: Folder) -> Folder:
        self._items[folder.id] = folder
        return folder

    def get_by_id(self, tenant_id: UUID, folder_id: UUID) -> Folder | None:
        folder = self._items.get(folder_id)
        if folder is None or folder.tenant_id != tenant_id:
            return None
        return folder

    def list_by_tenant(self, tenant_id: UUID) -> list[Folder]:
        return [f for f in self._items.values() if f.tenant_id == tenant_id]


class InMemoryAuditRepository:
    """In-memory store for AuditLog entities."""

    def __init__(self) -> None:
        self._items: list[AuditLog] = []

    def record(self, entry: AuditLog) -> AuditLog:
        self._items.append(entry)
        return entry

    def list_by_tenant(self, tenant_id: UUID, limit: int = 50) -> list[AuditLog]:
        entries = [e for e in self._items if e.tenant_id == tenant_id]
        return list(reversed(entries))[:limit]


class InMemoryIntegrationRepository:
    """In-memory store for IntegrationConnection entities."""

    def __init__(self) -> None:
        self._items: dict[UUID, IntegrationConnection] = {}

    def save(self, connection: IntegrationConnection) -> IntegrationConnection:
        self._items[connection.id] = connection
        return connection

    def get_by_provider(
        self, tenant_id: UUID, provider: DocumentSource
    ) -> IntegrationConnection | None:
        for conn in self._items.values():
            if conn.tenant_id == tenant_id and conn.provider == provider:
                return conn
        return None

    def list_by_tenant(self, tenant_id: UUID) -> list[IntegrationConnection]:
        return [c for c in self._items.values() if c.tenant_id == tenant_id]


class InMemoryVectorStore:
    """In-memory VectorStorePort using exact cosine similarity for unit tests."""

    def __init__(self, document_repo: InMemoryDocumentRepository) -> None:
        self._document_repo = document_repo
        self._chunks: dict[UUID, list[DocumentChunk]] = {}

    def upsert_chunks(
        self, tenant_id: UUID, document_id: UUID, chunks: list[DocumentChunk]
    ) -> None:
        self._chunks[document_id] = [
            c for c in chunks if c.tenant_id == tenant_id
        ]

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb) if na > 0 and nb > 0 else 0.0

    def search(
        self, tenant_id: UUID, query_embedding: list[float], limit: int = 5
    ) -> list[SearchResult]:
        scored: list[SearchResult] = []
        for doc_chunks in self._chunks.values():
            for chunk in doc_chunks:
                if chunk.tenant_id != tenant_id:
                    continue
                doc = self._document_repo.get_by_id(tenant_id, chunk.document_id)
                title = doc.title if doc else "unknown"
                scored.append(
                    SearchResult(
                        document_id=chunk.document_id,
                        document_title=title,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        score=self._cosine(query_embedding, chunk.embedding),
                    )
                )
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:limit]


class InMemoryWorkflowRepository:
    """In-memory WorkflowRepositoryPort."""

    def __init__(self) -> None:
        self._workflows: dict[UUID, Workflow] = {}
        self._states: dict[UUID, WorkflowState] = {}
        self._transitions: dict[UUID, WorkflowTransition] = {}

    def save_workflow(self, workflow: Workflow) -> Workflow:
        self._workflows[workflow.id] = workflow
        return workflow

    def list_workflows(
        self, tenant_id: UUID, only_active: bool = False
    ) -> list[Workflow]:
        return [
            w
            for w in self._workflows.values()
            if w.tenant_id == tenant_id and (not only_active or w.is_active)
        ]

    def get_workflow(self, tenant_id: UUID, workflow_id: UUID) -> Workflow | None:
        wf = self._workflows.get(workflow_id)
        if wf is None or wf.tenant_id != tenant_id:
            return None
        return wf

    def save_state(self, state: WorkflowState) -> WorkflowState:
        self._states[state.id] = state
        return state

    def list_states(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowState]:
        return sorted(
            [
                s
                for s in self._states.values()
                if s.tenant_id == tenant_id
                and (workflow_id is None or s.workflow_id == workflow_id)
            ],
            key=lambda s: s.sequence,
        )

    def save_transition(self, transition: WorkflowTransition) -> WorkflowTransition:
        self._transitions[transition.id] = transition
        return transition

    def list_transitions(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowTransition]:
        return [
            t
            for t in self._transitions.values()
            if t.tenant_id == tenant_id
            and (workflow_id is None or t.workflow_id == workflow_id)
        ]


class InMemoryBackupRepository:
    """In-memory BackupRepositoryPort."""

    def __init__(self) -> None:
        self._items: list[BackupRecord] = []

    def save(self, record: BackupRecord) -> BackupRecord:
        self._items.append(record)
        return record

    def list_by_tenant(self, tenant_id: UUID) -> list[BackupRecord]:
        return [r for r in reversed(self._items) if r.tenant_id == tenant_id]


class InMemorySavedViewRepository:
    """In-memory SavedViewRepositoryPort."""

    def __init__(self) -> None:
        self._items: dict[UUID, SavedView] = {}

    def save(self, view: SavedView) -> SavedView:
        self._items[view.id] = view
        return view

    def list_by_user(self, tenant_id: UUID, user_id: UUID) -> list[SavedView]:
        return [
            v
            for v in self._items.values()
            if v.tenant_id == tenant_id and v.user_id == user_id
        ]

    def delete(self, tenant_id: UUID, user_id: UUID, view_id: UUID) -> bool:
        v = self._items.get(view_id)
        if v is None or v.tenant_id != tenant_id or v.user_id != user_id:
            return False
        del self._items[view_id]
        return True


class InMemoryWebhookRepository:
    """In-memory WebhookRepositoryPort."""

    def __init__(self) -> None:
        self._subs: dict[UUID, WebhookSubscription] = {}
        self._deliveries: list[WebhookDelivery] = []

    def save_subscription(self, sub: WebhookSubscription) -> WebhookSubscription:
        self._subs[sub.id] = sub
        return sub

    def list_subscriptions(self, tenant_id: UUID) -> list[WebhookSubscription]:
        return [s for s in self._subs.values() if s.tenant_id == tenant_id]

    def record_delivery(self, delivery: WebhookDelivery) -> WebhookDelivery:
        self._deliveries.append(delivery)
        return delivery

    def list_deliveries(self, tenant_id: UUID, limit: int = 50) -> list[WebhookDelivery]:
        return [d for d in reversed(self._deliveries) if d.tenant_id == tenant_id][:limit]

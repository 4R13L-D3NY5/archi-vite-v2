"""FastAPI HTTP entrypoint wired to application use cases and PostgreSQL adapters."""

from datetime import datetime
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.application.ports import (
    AuditRepositoryPort,
    BackupRepositoryPort,
    DmsProviderPort,
    DocumentRepositoryPort,
    EmailIngestPort,
    EmbeddingPort,
    FolderRepositoryPort,
    IntegrationRepositoryPort,
    JobQueuePort,
    LlmPort,
    SavedViewRepositoryPort,
    SignaturePort,
    StoragePort,
    TenantRepositoryPort,
    TextExtractorPort,
    TokenPayload,
    UserRepositoryPort,
    VectorStorePort,
    WebhookDispatcherPort,
    WebhookRepositoryPort,
    WorkflowRepositoryPort,
)
from app.application.use_cases.admin_tools import (
    CreateBackupUseCase,
    ImportHierarchyUseCase,
)
from app.application.use_cases.ai import (
    IndexDocumentUseCase,
    SemanticSearchUseCase,
)
from app.application.use_cases.auth import (
    LoginCommand,
    LoginUseCase,
    RegisterTenantCommand,
    RegisterTenantUseCase,
)
from app.application.use_cases.documents import (
    ListAuditLogsUseCase,
    ListDocumentsUseCase,
    UploadDocumentCommand,
    UploadDocumentUseCase,
)
from app.application.use_cases.enterprise import (
    CreateWebhookCommand,
    CreateWebhookUseCase,
    DispatchWebhookEventUseCase,
    IngestEmailAttachmentsUseCase,
)
from app.application.use_cases.folders import (
    CreateFolderCommand,
    CreateFolderUseCase,
)
from app.application.use_cases.integrations import (
    ConnectDmsCommand,
    ConnectDmsUseCase,
    SyncDmsCommand,
    SyncDmsDocumentsUseCase,
)
from app.application.use_cases.signatures import SignDocumentUseCase
from app.application.use_cases.workflow import (
    CreateStateCommand,
    CreateTransitionCommand,
    CreateWorkflowCommand,
    CreateWorkflowStateUseCase,
    CreateWorkflowTransitionUseCase,
    CreateWorkflowUseCase,
    ToggleWorkflowActiveUseCase,
    TransitionDocumentStateUseCase,
)
from app.domain.entities import (
    AuditLog,
    BackupRecord,
    Document,
    DocumentSource,
    Folder,
    IntegrationConnection,
    Role,
    SavedView,
    User,
    WebhookDelivery,
    WebhookSubscription,
    Workflow,
    WorkflowState,
    WorkflowTransition,
)
from app.domain.exceptions import (
    DuplicateEntityError,
    EntityNotFoundError,
    UnauthorizedActionError,
    ValidationError,
)
from app.infrastructure.ai.embedder import DeterministicHashEmbedder
from app.infrastructure.ai.llm_providers import build_llm, build_text_extractor
from app.infrastructure.ai.queue import RedisJobQueue
from app.infrastructure.config import get_settings
from app.infrastructure.dms.google_drive_adapter import GoogleDriveAdapter
from app.infrastructure.dms.sharepoint_adapter import SharePointGraphAdapter
from app.infrastructure.dms.webdav_dms_adapter import WebDavDmsAdapter
from app.infrastructure.ingest.imap_adapter import ImapEmailIngestAdapter
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.repositories import (
    SqlAlchemyAuditRepository,
    SqlAlchemyBackupRepository,
    SqlAlchemyDocumentRepository,
    SqlAlchemyFolderRepository,
    SqlAlchemyIntegrationRepository,
    SqlAlchemySavedViewRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
    SqlAlchemyVectorStore,
    SqlAlchemyWebhookRepository,
    SqlAlchemyWorkflowRepository,
)
from app.infrastructure.security.auth_adapters import (
    BcryptPasswordHasher,
    JwtTokenService,
)
from app.infrastructure.security.cipher import FernetSecretCipher
from app.infrastructure.security.pdf_signer import PyHankoSignatureAdapter
from app.infrastructure.security.sso_adapters import OidcSsoProvider
from app.infrastructure.storage.factory import build_storage
from app.infrastructure.webhooks.hmac_dispatcher import HmacWebhookDispatcher

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.4.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
_bearer_scheme = HTTPBearer()
_hasher = BcryptPasswordHasher()
_token_service = JwtTokenService(
    secret_key=settings.jwt_secret_key,
    algorithm=settings.jwt_algorithm,
    expire_minutes=settings.jwt_expire_minutes,
)


def get_tenant_repo(db: Session = Depends(get_db)) -> TenantRepositoryPort:
    return SqlAlchemyTenantRepository(db)


def get_user_repo(db: Session = Depends(get_db)) -> UserRepositoryPort:
    return SqlAlchemyUserRepository(db)


def get_folder_repo(db: Session = Depends(get_db)) -> FolderRepositoryPort:
    return SqlAlchemyFolderRepository(db)


def get_document_repo(db: Session = Depends(get_db)) -> DocumentRepositoryPort:
    return SqlAlchemyDocumentRepository(db)


def get_audit_repo(db: Session = Depends(get_db)) -> AuditRepositoryPort:
    return SqlAlchemyAuditRepository(db)


def get_integration_repo(db: Session = Depends(get_db)) -> IntegrationRepositoryPort:
    return SqlAlchemyIntegrationRepository(
        db, cipher=FernetSecretCipher(settings.encryption_key)
    )


def get_dms_providers() -> dict[DocumentSource, DmsProviderPort]:
    return {
        DocumentSource.GOOGLE_DRIVE: GoogleDriveAdapter(),
        DocumentSource.SHAREPOINT: SharePointGraphAdapter(),
        DocumentSource.EXTERNAL_DMS: WebDavDmsAdapter(),
    }


def get_vector_store(db: Session = Depends(get_db)) -> VectorStorePort:
    return SqlAlchemyVectorStore(db)


def get_embedder() -> EmbeddingPort:
    return DeterministicHashEmbedder()


def get_text_extractor() -> TextExtractorPort:
    return build_text_extractor(settings)


def get_llm() -> LlmPort:
    return build_llm(settings)


def get_job_queue() -> JobQueuePort:
    return RedisJobQueue(settings.redis_url)


def get_workflow_repo(db: Session = Depends(get_db)) -> WorkflowRepositoryPort:
    return SqlAlchemyWorkflowRepository(db)


def get_backup_repo(db: Session = Depends(get_db)) -> BackupRepositoryPort:
    return SqlAlchemyBackupRepository(db)


def get_saved_view_repo(db: Session = Depends(get_db)) -> SavedViewRepositoryPort:
    return SqlAlchemySavedViewRepository(db)


def get_webhook_repo(db: Session = Depends(get_db)) -> WebhookRepositoryPort:
    return SqlAlchemyWebhookRepository(
        db, cipher=FernetSecretCipher(settings.encryption_key)
    )


def get_webhook_dispatcher() -> WebhookDispatcherPort:
    return HmacWebhookDispatcher()


def get_email_ingest() -> EmailIngestPort:
    return ImapEmailIngestAdapter()


def get_sso_provider() -> OidcSsoProvider:
    return OidcSsoProvider()


def get_pdf_signer() -> SignaturePort:
    return PyHankoSignatureAdapter()


def get_storage() -> StoragePort:
    return build_storage(settings)


def get_current_actor(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
) -> TokenPayload:
    """Validate Bearer JWT and return authenticated actor claims."""
    try:
        return _token_service.decode_access_token(credentials.credentials)
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


class RegisterTenantRequest(BaseModel):
    tenant_name: str
    tenant_slug: str
    admin_email: str
    admin_password: str


class LoginRequest(BaseModel):
    tenant_slug: str
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: UUID
    user_id: UUID
    role: Role


class DocumentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    title: str
    mime_type: str
    size_bytes: int
    source: DocumentSource
    folder_id: UUID | None
    workflow_id: UUID | None = None
    state_id: UUID | None = None
    retention_months: int | None = None
    physical_location: str | None = None
    ai_metadata: dict | None = None
    content_sha256: str | None = None
    signed_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_domain(cls, doc: Document) -> "DocumentResponse":
        return cls(
            id=doc.id,
            tenant_id=doc.tenant_id,
            title=doc.title,
            mime_type=doc.mime_type,
            size_bytes=doc.size_bytes,
            source=doc.source,
            folder_id=doc.folder_id,
            workflow_id=doc.workflow_id,
            state_id=doc.state_id,
            retention_months=doc.retention_months,
            physical_location=doc.physical_location,
            ai_metadata=doc.ai_metadata,
            content_sha256=doc.content_sha256,
            signed_at=doc.signed_at,
            created_at=doc.created_at,
        )


class AuditLogResponse(BaseModel):
    id: UUID
    actor_user_id: UUID
    action: str
    resource_type: str
    resource_id: UUID
    created_at: datetime

    @classmethod
    def from_domain(cls, entry: AuditLog) -> "AuditLogResponse":
        return cls(
            id=entry.id,
            actor_user_id=entry.actor_user_id,
            action=entry.action,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            created_at=entry.created_at,
        )


@app.get("/health")
def health_check() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok", "service": settings.app_name}


@app.post("/api/v1/auth/register", response_model=AuthResponse, status_code=201)
def register_tenant(
    payload: RegisterTenantRequest,
    tenant_repo: TenantRepositoryPort = Depends(get_tenant_repo),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
) -> AuthResponse:
    """Create a new tenant workspace and its initial ADMIN user."""
    use_case = RegisterTenantUseCase(tenant_repo, user_repo, _hasher, _token_service)
    try:
        result = use_case.execute(
            RegisterTenantCommand(
                tenant_name=payload.tenant_name,
                tenant_slug=payload.tenant_slug,
                admin_email=payload.admin_email,
                admin_password=payload.admin_password,
            )
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DuplicateEntityError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return AuthResponse(
        access_token=result.access_token,
        tenant_id=result.tenant.id,
        user_id=result.user.id,
        role=result.user.role,
    )


@app.post("/api/v1/auth/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    tenant_repo: TenantRepositoryPort = Depends(get_tenant_repo),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
) -> AuthResponse:
    """Authenticate an existing user and issue a JWT."""
    use_case = LoginUseCase(tenant_repo, user_repo, _hasher, _token_service)
    try:
        result = use_case.execute(
            LoginCommand(
                tenant_slug=payload.tenant_slug,
                email=payload.email,
                password=payload.password,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    return AuthResponse(
        access_token=result.access_token,
        tenant_id=result.tenant.id,
        user_id=result.user.id,
        role=result.user.role,
    )


@app.post("/api/v1/documents", response_model=DocumentResponse, status_code=201)
async def upload_document(
    actor: TokenPayload = Depends(get_current_actor),
    file: UploadFile = File(...),
    folder_id: UUID | None = Form(default=None),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    folder_repo: FolderRepositoryPort = Depends(get_folder_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
    storage: StoragePort = Depends(get_storage),
    job_queue: JobQueuePort = Depends(get_job_queue),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
    dispatcher: WebhookDispatcherPort = Depends(get_webhook_dispatcher),
) -> DocumentResponse:
    """Upload a document into the authenticated actor's tenant workspace."""
    content = await file.read()
    use_case = UploadDocumentUseCase(
        document_repo=document_repo,
        storage=storage,
        folder_repo=folder_repo,
        audit_repo=audit_repo,
    )
    try:
        document = use_case.execute(
            UploadDocumentCommand(
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                title=file.filename or "untitled",
                mime_type=file.content_type or "application/octet-stream",
                content=content,
                folder_id=folder_id,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    job_queue.enqueue_document_indexing(actor.tenant_id, document.id)
    DispatchWebhookEventUseCase(webhook_repo, dispatcher).execute(
        tenant_id=actor.tenant_id,
        event="document.uploaded",
        payload={"document_id": str(document.id), "title": document.title},
    )
    return DocumentResponse.from_domain(document)


@app.get("/api/v1/documents", response_model=list[DocumentResponse])
def list_documents(
    actor: TokenPayload = Depends(get_current_actor),
    folder_id: UUID | None = None,
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
) -> list[DocumentResponse]:
    """List documents belonging to the authenticated actor's tenant."""
    use_case = ListDocumentsUseCase(document_repo=document_repo)
    docs = use_case.execute(tenant_id=actor.tenant_id, folder_id=folder_id)
    return [DocumentResponse.from_domain(doc) for doc in docs]


@app.get("/api/v1/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    actor: TokenPayload = Depends(get_current_actor),
    limit: int = 50,
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> list[AuditLogResponse]:
    """List tenant audit logs (ADMIN only)."""
    use_case = ListAuditLogsUseCase(audit_repo=audit_repo)
    try:
        entries = use_case.execute(
            tenant_id=actor.tenant_id, actor_role=actor.role, limit=limit
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return [AuditLogResponse.from_domain(entry) for entry in entries]


class ConnectIntegrationRequest(BaseModel):
    access_token: str
    base_url: str | None = None
    refresh_token: str | None = None


class IntegrationResponse(BaseModel):
    id: UUID
    provider: DocumentSource
    base_url: str | None
    sync_cursor: str | None
    is_active: bool
    updated_at: datetime

    @classmethod
    def from_domain(cls, conn: IntegrationConnection) -> "IntegrationResponse":
        return cls(
            id=conn.id,
            provider=conn.provider,
            base_url=conn.base_url,
            sync_cursor=conn.sync_cursor,
            is_active=conn.is_active,
            updated_at=conn.updated_at,
        )


class SyncIntegrationResponse(BaseModel):
    synced_count: int
    next_cursor: str | None


@app.post("/api/v1/integrations/{provider}", response_model=IntegrationResponse)
def connect_integration(
    provider: DocumentSource,
    payload: ConnectIntegrationRequest,
    actor: TokenPayload = Depends(get_current_actor),
    integration_repo: IntegrationRepositoryPort = Depends(get_integration_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> IntegrationResponse:
    """Connect or update an external DMS provider (ADMIN only)."""
    use_case = ConnectDmsUseCase(integration_repo=integration_repo, audit_repo=audit_repo)
    try:
        conn = use_case.execute(
            ConnectDmsCommand(
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                provider=provider,
                access_token=payload.access_token,
                base_url=payload.base_url,
                refresh_token=payload.refresh_token,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return IntegrationResponse.from_domain(conn)


@app.get("/api/v1/integrations", response_model=list[IntegrationResponse])
def list_integrations(
    actor: TokenPayload = Depends(get_current_actor),
    integration_repo: IntegrationRepositoryPort = Depends(get_integration_repo),
) -> list[IntegrationResponse]:
    """List external DMS integrations configured for the tenant."""
    return [
        IntegrationResponse.from_domain(c)
        for c in integration_repo.list_by_tenant(actor.tenant_id)
    ]


@app.post("/api/v1/integrations/{provider}/sync", response_model=SyncIntegrationResponse)
def sync_integration(
    provider: DocumentSource,
    actor: TokenPayload = Depends(get_current_actor),
    integration_repo: IntegrationRepositoryPort = Depends(get_integration_repo),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
    storage: StoragePort = Depends(get_storage),
    providers: dict[DocumentSource, DmsProviderPort] = Depends(get_dms_providers),
) -> SyncIntegrationResponse:
    """Trigger incremental document sync from an external DMS provider."""
    use_case = SyncDmsDocumentsUseCase(
        integration_repo=integration_repo,
        document_repo=document_repo,
        storage=storage,
        providers=providers,
        audit_repo=audit_repo,
    )
    try:
        result = use_case.execute(
            SyncDmsCommand(
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                provider=provider,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SyncIntegrationResponse(
        synced_count=result.synced_count,
        next_cursor=result.next_cursor,
    )


class IndexDocumentResponse(BaseModel):
    document_id: UUID
    chunks_indexed: int


class SearchRequest(BaseModel):
    query: str
    limit: int = 5


class SearchMatchResponse(BaseModel):
    document_id: UUID
    document_title: str
    chunk_index: int
    content: str
    score: float


class SearchResponse(BaseModel):
    query: str
    summary: str
    results: list[SearchMatchResponse]


@app.post("/api/v1/documents/{document_id}/index", response_model=IndexDocumentResponse)
def index_document_now(
    document_id: UUID,
    actor: TokenPayload = Depends(get_current_actor),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    storage: StoragePort = Depends(get_storage),
    extractor: TextExtractorPort = Depends(get_text_extractor),
    embedder: EmbeddingPort = Depends(get_embedder),
    vector_store: VectorStorePort = Depends(get_vector_store),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
    llm: LlmPort = Depends(get_llm),
) -> IndexDocumentResponse:
    """Synchronously index a document for immediate semantic search availability."""
    if actor.role not in {Role.ADMIN, Role.EDITOR}:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")
    use_case = IndexDocumentUseCase(
        document_repo=document_repo,
        storage=storage,
        extractor=extractor,
        embedder=embedder,
        vector_store=vector_store,
        audit_repo=audit_repo,
        llm=llm,
    )
    try:
        count = use_case.execute(
            tenant_id=actor.tenant_id,
            document_id=document_id,
            actor_user_id=actor.user_id,
        )
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return IndexDocumentResponse(document_id=document_id, chunks_indexed=count)


@app.post("/api/v1/search", response_model=SearchResponse)
def semantic_search(
    payload: SearchRequest,
    actor: TokenPayload = Depends(get_current_actor),
    embedder: EmbeddingPort = Depends(get_embedder),
    vector_store: VectorStorePort = Depends(get_vector_store),
    llm: LlmPort = Depends(get_llm),
) -> SearchResponse:
    """Semantic search / RAG retrieval scoped strictly to the actor's tenant."""
    use_case = SemanticSearchUseCase(
        embedder=embedder, vector_store=vector_store, llm=llm
    )
    try:
        res = use_case.execute(
            tenant_id=actor.tenant_id, query=payload.query, limit=payload.limit
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SearchResponse(
        query=res.query,
        summary=res.summary,
        results=[
            SearchMatchResponse(
                document_id=r.document_id,
                document_title=r.document_title,
                chunk_index=r.chunk_index,
                content=r.content,
                score=r.score,
            )
            for r in res.results
        ],
    )


class FolderCreateRequest(BaseModel):
    name: str
    parent_id: UUID | None = None
    abbreviation: str | None = None
    is_physical_location: bool = False
    retention_months: int | None = None


class FolderResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    parent_id: UUID | None
    abbreviation: str | None = None
    is_physical_location: bool = False
    retention_months: int | None = None
    workflow_id: UUID | None = None
    state_id: UUID | None = None
    created_at: datetime

    @classmethod
    def from_domain(cls, folder: Folder) -> "FolderResponse":
        return cls(
            id=folder.id,
            tenant_id=folder.tenant_id,
            name=folder.name,
            parent_id=folder.parent_id,
            abbreviation=folder.abbreviation,
            is_physical_location=folder.is_physical_location,
            retention_months=folder.retention_months,
            workflow_id=folder.workflow_id,
            state_id=folder.state_id,
            created_at=folder.created_at,
        )


@app.get("/api/v1/folders", response_model=list[FolderResponse])
def list_folders(
    actor: TokenPayload = Depends(get_current_actor),
    folder_repo: FolderRepositoryPort = Depends(get_folder_repo),
) -> list[FolderResponse]:
    """List all folders belonging to the actor's tenant."""
    return [FolderResponse.from_domain(f) for f in folder_repo.list_by_tenant(actor.tenant_id)]


@app.post("/api/v1/folders", response_model=FolderResponse, status_code=201)
def create_folder(
    payload: FolderCreateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    folder_repo: FolderRepositoryPort = Depends(get_folder_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> FolderResponse:
    """Create a folder inside the actor's tenant workspace."""
    use_case = CreateFolderUseCase(folder_repo=folder_repo, audit_repo=audit_repo)
    try:
        folder = use_case.execute(
            CreateFolderCommand(
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                name=payload.name,
                parent_id=payload.parent_id,
                abbreviation=payload.abbreviation,
                is_physical_location=payload.is_physical_location,
                retention_months=payload.retention_months,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return FolderResponse.from_domain(folder)


@app.get("/api/v1/documents/{document_id}/content")
def get_document_content(
    document_id: UUID,
    actor: TokenPayload = Depends(get_current_actor),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    storage: StoragePort = Depends(get_storage),
) -> Response:
    """Stream raw document bytes for inline preview or download."""
    doc = document_repo.get_by_id(actor.tenant_id, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        data = storage.get_object(doc.storage_key)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{doc.title}"'},
    )


class UserResponse(BaseModel):
    id: UUID
    email: str
    role: Role
    is_active: bool
    created_at: datetime

    @classmethod
    def from_domain(cls, user: User) -> "UserResponse":
        return cls(
            id=user.id,
            email=user.email,
            role=user.role,
            is_active=user.is_active,
            created_at=user.created_at,
        )


class CreateUserRequest(BaseModel):
    email: str
    password: str
    role: Role = Role.EDITOR


@app.get("/api/v1/users", response_model=list[UserResponse])
def list_users(
    actor: TokenPayload = Depends(get_current_actor),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
) -> list[UserResponse]:
    """List users in the tenant (ADMIN only)."""
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can list users.")
    return [UserResponse.from_domain(u) for u in user_repo.list_by_tenant(actor.tenant_id)]


@app.post("/api/v1/users", response_model=UserResponse, status_code=201)
def create_user(
    payload: CreateUserRequest,
    actor: TokenPayload = Depends(get_current_actor),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
) -> UserResponse:
    """Create a user inside the tenant (ADMIN only)."""
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can create users.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters.")
    normalized_email = payload.email.strip().lower()
    if user_repo.get_by_email(actor.tenant_id, normalized_email) is not None:
        raise HTTPException(status_code=409, detail="User email already exists in tenant.")
    try:
        user = user_repo.save(
            User(
                tenant_id=actor.tenant_id,
                email=normalized_email,
                password_hash=_hasher.hash(payload.password),
                role=payload.role,
            )
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return UserResponse.from_domain(user)


class WorkflowCreateRequest(BaseModel):
    name: str
    description: str | None = None
    is_active: bool = True


class WorkflowToggleRequest(BaseModel):
    is_active: bool


class WorkflowResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_active: bool

    @classmethod
    def from_domain(cls, wf: Workflow) -> "WorkflowResponse":
        return cls(
            id=wf.id,
            name=wf.name,
            description=wf.description,
            is_active=wf.is_active,
        )


class WorkflowStateRequest(BaseModel):
    workflow_id: UUID
    name: str
    color: str = "#a855f7"
    sequence: int = 1
    applies_to: str = "both"
    requires_signature: bool = False


class WorkflowStateResponse(BaseModel):
    id: UUID
    workflow_id: UUID
    name: str
    color: str
    sequence: int
    applies_to: str
    requires_signature: bool = False

    @classmethod
    def from_domain(cls, state: WorkflowState) -> "WorkflowStateResponse":
        return cls(
            id=state.id,
            workflow_id=state.workflow_id,
            name=state.name,
            color=state.color,
            sequence=state.sequence,
            applies_to=state.applies_to,
            requires_signature=state.requires_signature,
        )


class WorkflowTransitionRequest(BaseModel):
    workflow_id: UUID
    from_state_id: UUID
    to_state_id: UUID


class WorkflowTransitionResponse(BaseModel):
    id: UUID
    workflow_id: UUID
    from_state_id: UUID
    to_state_id: UUID

    @classmethod
    def from_domain(cls, t: WorkflowTransition) -> "WorkflowTransitionResponse":
        return cls(
            id=t.id,
            workflow_id=t.workflow_id,
            from_state_id=t.from_state_id,
            to_state_id=t.to_state_id,
        )


class DocumentStateUpdateRequest(BaseModel):
    state_id: UUID


@app.get("/api/v1/workflows", response_model=list[WorkflowResponse])
def list_workflows(
    only_active: bool = False,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> list[WorkflowResponse]:
    """List workflows for the tenant; multiple workflows can be active concurrently."""
    return [
        WorkflowResponse.from_domain(w)
        for w in workflow_repo.list_workflows(actor.tenant_id, only_active=only_active)
    ]


@app.post("/api/v1/workflows", response_model=WorkflowResponse, status_code=201)
def create_workflow(
    payload: WorkflowCreateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> WorkflowResponse:
    """Create a named workflow (ADMIN only)."""
    use_case = CreateWorkflowUseCase(workflow_repo)
    try:
        wf = use_case.execute(
            CreateWorkflowCommand(
                tenant_id=actor.tenant_id,
                actor_role=actor.role,
                name=payload.name,
                description=payload.description,
                is_active=payload.is_active,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WorkflowResponse.from_domain(wf)


@app.patch("/api/v1/workflows/{workflow_id}/active", response_model=WorkflowResponse)
def toggle_workflow_active(
    workflow_id: UUID,
    payload: WorkflowToggleRequest,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> WorkflowResponse:
    """Activate or deactivate a workflow (ADMIN only)."""
    use_case = ToggleWorkflowActiveUseCase(workflow_repo)
    try:
        wf = use_case.execute(actor.tenant_id, actor.role, workflow_id, payload.is_active)
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return WorkflowResponse.from_domain(wf)


@app.get("/api/v1/workflow/states", response_model=list[WorkflowStateResponse])
def list_workflow_states(
    workflow_id: UUID | None = None,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> list[WorkflowStateResponse]:
    return [
        WorkflowStateResponse.from_domain(s)
        for s in workflow_repo.list_states(actor.tenant_id, workflow_id=workflow_id)
    ]


@app.post("/api/v1/workflow/states", response_model=WorkflowStateResponse, status_code=201)
def create_workflow_state(
    payload: WorkflowStateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> WorkflowStateResponse:
    use_case = CreateWorkflowStateUseCase(workflow_repo)
    try:
        state = use_case.execute(
            CreateStateCommand(
                tenant_id=actor.tenant_id,
                actor_role=actor.role,
                workflow_id=payload.workflow_id,
                name=payload.name,
                color=payload.color,
                sequence=payload.sequence,
                applies_to=payload.applies_to,
                requires_signature=payload.requires_signature,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WorkflowStateResponse.from_domain(state)


@app.get("/api/v1/workflow/transitions", response_model=list[WorkflowTransitionResponse])
def list_workflow_transitions(
    workflow_id: UUID | None = None,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> list[WorkflowTransitionResponse]:
    return [
        WorkflowTransitionResponse.from_domain(t)
        for t in workflow_repo.list_transitions(actor.tenant_id, workflow_id=workflow_id)
    ]


@app.post("/api/v1/workflow/transitions", response_model=WorkflowTransitionResponse, status_code=201)
def create_workflow_transition(
    payload: WorkflowTransitionRequest,
    actor: TokenPayload = Depends(get_current_actor),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
) -> WorkflowTransitionResponse:
    use_case = CreateWorkflowTransitionUseCase(workflow_repo)
    try:
        t = use_case.execute(
            CreateTransitionCommand(
                tenant_id=actor.tenant_id,
                actor_role=actor.role,
                workflow_id=payload.workflow_id,
                from_state_id=payload.from_state_id,
                to_state_id=payload.to_state_id,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WorkflowTransitionResponse.from_domain(t)


@app.post("/api/v1/documents/{document_id}/state", response_model=DocumentResponse)
def update_document_state(
    document_id: UUID,
    payload: DocumentStateUpdateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    workflow_repo: WorkflowRepositoryPort = Depends(get_workflow_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
    dispatcher: WebhookDispatcherPort = Depends(get_webhook_dispatcher),
) -> DocumentResponse:
    use_case = TransitionDocumentStateUseCase(document_repo, workflow_repo, audit_repo)
    try:
        doc = use_case.execute(
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            document_id=document_id,
            target_state_id=payload.state_id,
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    DispatchWebhookEventUseCase(webhook_repo, dispatcher).execute(
        tenant_id=actor.tenant_id,
        event="document.state_changed",
        payload={"document_id": str(doc.id), "state_id": str(doc.state_id)},
    )
    return DocumentResponse.from_domain(doc)


@app.post("/api/v1/import/structure")
async def import_structure(
    actor: TokenPayload = Depends(get_current_actor),
    file: UploadFile = File(...),
    folder_repo: FolderRepositoryPort = Depends(get_folder_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> dict[str, int]:
    """Import folder hierarchy from an Excel (.xlsx) or CSV file."""
    content = await file.read()
    use_case = ImportHierarchyUseCase(folder_repo, audit_repo)
    try:
        created = use_case.execute(
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            filename=file.filename or "import.csv",
            content=content,
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"created_folders": created}


@app.get("/api/v1/reports/documents", response_model=list[DocumentResponse])
def report_documents(
    actor: TokenPayload = Depends(get_current_actor),
    source: DocumentSource | None = None,
    state_id: UUID | None = None,
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
) -> list[DocumentResponse]:
    """Parameterized document report filtered by source and/or workflow state."""
    docs = document_repo.list_by_tenant(actor.tenant_id)
    filtered = [
        d
        for d in docs
        if (source is None or d.source == source)
        and (state_id is None or d.state_id == state_id)
    ]
    return [DocumentResponse.from_domain(d) for d in filtered]


class BackupResponse(BaseModel):
    id: UUID
    backup_type: str
    size_bytes: int
    status: str
    created_at: datetime

    @classmethod
    def from_domain(cls, rec: BackupRecord) -> "BackupResponse":
        return cls(
            id=rec.id,
            backup_type=rec.backup_type,
            size_bytes=rec.size_bytes,
            status=rec.status,
            created_at=rec.created_at,
        )


@app.get("/api/v1/backups", response_model=list[BackupResponse])
def list_backups(
    actor: TokenPayload = Depends(get_current_actor),
    backup_repo: BackupRepositoryPort = Depends(get_backup_repo),
) -> list[BackupResponse]:
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can view backups.")
    return [BackupResponse.from_domain(b) for b in backup_repo.list_by_tenant(actor.tenant_id)]


@app.post("/api/v1/backups", response_model=BackupResponse, status_code=201)
def create_backup(
    backup_type: str = "full",
    actor: TokenPayload = Depends(get_current_actor),
    folder_repo: FolderRepositoryPort = Depends(get_folder_repo),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    backup_repo: BackupRepositoryPort = Depends(get_backup_repo),
    storage: StoragePort = Depends(get_storage),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> BackupResponse:
    use_case = CreateBackupUseCase(
        folder_repo, document_repo, backup_repo, storage, audit_repo
    )
    try:
        rec = use_case.execute(
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            backup_type=backup_type,
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return BackupResponse.from_domain(rec)


class SavedViewCreateRequest(BaseModel):
    name: str
    config_json: str


class SavedViewResponse(BaseModel):
    id: UUID
    name: str
    config_json: str
    created_at: datetime

    @classmethod
    def from_domain(cls, view: SavedView) -> "SavedViewResponse":
        return cls(
            id=view.id,
            name=view.name,
            config_json=view.config_json,
            created_at=view.created_at,
        )


@app.get("/api/v1/views", response_model=list[SavedViewResponse])
def list_saved_views(
    actor: TokenPayload = Depends(get_current_actor),
    view_repo: SavedViewRepositoryPort = Depends(get_saved_view_repo),
) -> list[SavedViewResponse]:
    """List saved workspace views for the authenticated user."""
    return [
        SavedViewResponse.from_domain(v)
        for v in view_repo.list_by_user(actor.tenant_id, actor.user_id)
    ]


@app.post("/api/v1/views", response_model=SavedViewResponse, status_code=201)
def create_saved_view(
    payload: SavedViewCreateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    view_repo: SavedViewRepositoryPort = Depends(get_saved_view_repo),
) -> SavedViewResponse:
    """Persist a named workspace view configuration in PostgreSQL."""
    try:
        view = view_repo.save(
            SavedView(
                tenant_id=actor.tenant_id,
                user_id=actor.user_id,
                name=payload.name.strip(),
                config_json=payload.config_json,
            )
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SavedViewResponse.from_domain(view)


@app.delete("/api/v1/views/{view_id}", status_code=204)
def delete_saved_view(
    view_id: UUID,
    actor: TokenPayload = Depends(get_current_actor),
    view_repo: SavedViewRepositoryPort = Depends(get_saved_view_repo),
) -> None:
    """Delete a saved view belonging to the authenticated user."""
    deleted = view_repo.delete(actor.tenant_id, actor.user_id, view_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved view not found.")


class WebhookCreateRequest(BaseModel):
    url: str
    secret: str
    events: list[str] = ["*"]


class WebhookSubscriptionResponse(BaseModel):
    id: UUID
    url: str
    events: list[str]
    is_active: bool
    created_at: datetime

    @classmethod
    def from_domain(cls, sub: WebhookSubscription) -> "WebhookSubscriptionResponse":
        return cls(
            id=sub.id,
            url=sub.url,
            events=sub.events,
            is_active=sub.is_active,
            created_at=sub.created_at,
        )


class WebhookDeliveryResponse(BaseModel):
    id: UUID
    subscription_id: UUID
    event: str
    status_code: int
    success: bool
    response_body: str
    created_at: datetime

    @classmethod
    def from_domain(cls, d: WebhookDelivery) -> "WebhookDeliveryResponse":
        return cls(
            id=d.id,
            subscription_id=d.subscription_id,
            event=d.event,
            status_code=d.status_code,
            success=d.success,
            response_body=d.response_body,
            created_at=d.created_at,
        )


class WebhookTestRequest(BaseModel):
    event: str = "document.uploaded"
    sample_title: str = "webhook_test.pdf"


@app.get("/api/v1/webhooks", response_model=list[WebhookSubscriptionResponse])
def list_webhooks(
    actor: TokenPayload = Depends(get_current_actor),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
) -> list[WebhookSubscriptionResponse]:
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can list webhooks.")
    return [
        WebhookSubscriptionResponse.from_domain(s)
        for s in webhook_repo.list_subscriptions(actor.tenant_id)
    ]


@app.post("/api/v1/webhooks", response_model=WebhookSubscriptionResponse, status_code=201)
def create_webhook(
    payload: WebhookCreateRequest,
    actor: TokenPayload = Depends(get_current_actor),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> WebhookSubscriptionResponse:
    use_case = CreateWebhookUseCase(webhook_repo, audit_repo)
    try:
        sub = use_case.execute(
            CreateWebhookCommand(
                tenant_id=actor.tenant_id,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                url=payload.url,
                secret=payload.secret,
                events=payload.events,
            )
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WebhookSubscriptionResponse.from_domain(sub)


@app.get("/api/v1/webhooks/deliveries", response_model=list[WebhookDeliveryResponse])
def list_webhook_deliveries(
    actor: TokenPayload = Depends(get_current_actor),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
) -> list[WebhookDeliveryResponse]:
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can view deliveries.")
    return [
        WebhookDeliveryResponse.from_domain(d)
        for d in webhook_repo.list_deliveries(actor.tenant_id)
    ]


@app.post("/api/v1/webhooks/test", response_model=list[WebhookDeliveryResponse])
def trigger_test_webhook(
    payload: WebhookTestRequest,
    actor: TokenPayload = Depends(get_current_actor),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
    dispatcher: WebhookDispatcherPort = Depends(get_webhook_dispatcher),
) -> list[WebhookDeliveryResponse]:
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Only ADMIN users can trigger test webhooks.")
    deliveries = DispatchWebhookEventUseCase(webhook_repo, dispatcher).execute(
        tenant_id=actor.tenant_id,
        event=payload.event,
        payload={"title": payload.sample_title, "triggered_by": str(actor.user_id)},
    )
    return [WebhookDeliveryResponse.from_domain(d) for d in deliveries]


class EmailIngestRequest(BaseModel):
    host: str
    port: int = 993
    username: str
    password: str
    folder_id: UUID | None = None


@app.post("/api/v1/ingest/email/sync", response_model=list[DocumentResponse])
def sync_email_ingest(
    payload: EmailIngestRequest,
    actor: TokenPayload = Depends(get_current_actor),
    email_ingest: EmailIngestPort = Depends(get_email_ingest),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    storage: StoragePort = Depends(get_storage),
    job_queue: JobQueuePort = Depends(get_job_queue),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
) -> list[DocumentResponse]:
    """Ingest unread email attachments into the tenant DMS workspace."""
    use_case = IngestEmailAttachmentsUseCase(
        email_ingest=email_ingest,
        document_repo=document_repo,
        storage=storage,
        job_queue=job_queue,
        audit_repo=audit_repo,
    )
    try:
        docs = use_case.execute(
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            host=payload.host,
            port=payload.port,
            username=payload.username,
            password=payload.password,
            folder_id=payload.folder_id,
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return [DocumentResponse.from_domain(d) for d in docs]


def _sso_client_creds(provider: str) -> tuple[str, str]:
    p = provider.lower()
    if p == "google":
        return settings.google_sso_client_id or "", settings.google_sso_client_secret or ""
    if p == "microsoft":
        return settings.microsoft_sso_client_id or "", settings.microsoft_sso_client_secret or ""
    raise ValidationError(f"Unsupported SSO provider '{provider}'.")


class SsoCallbackRequest(BaseModel):
    tenant_slug: str
    code: str
    redirect_uri: str


@app.get("/api/v1/auth/sso/{provider}/authorize")
def sso_authorize(
    provider: str,
    redirect_uri: str,
    state: str = "archi-vite-v2",
    sso: OidcSsoProvider = Depends(get_sso_provider),
) -> dict[str, str]:
    """Build OIDC authorization URL for Google Workspace or Microsoft Entra ID."""
    try:
        client_id, _ = _sso_client_creds(provider)
        url = sso.build_authorize_url(provider, client_id, redirect_uri, state)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"authorize_url": url}


@app.post("/api/v1/auth/sso/{provider}/callback", response_model=AuthResponse)
def sso_callback(
    provider: str,
    payload: SsoCallbackRequest,
    tenant_repo: TenantRepositoryPort = Depends(get_tenant_repo),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
    sso: OidcSsoProvider = Depends(get_sso_provider),
) -> AuthResponse:
    """Exchange OIDC code for email, verify tenant membership, and issue JWT."""
    try:
        client_id, client_secret = _sso_client_creds(provider)
        email = sso.exchange_code_for_email(
            provider=provider,
            code=payload.code,
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=payload.redirect_uri,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    tenant = tenant_repo.get_by_slug(payload.tenant_slug.strip().lower())
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    user = user_repo.get_by_email(tenant.id, email)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="User not provisioned in this tenant.")

    return AuthResponse(
        access_token=_token_service.create_access_token(user),
        tenant_id=tenant.id,
        user_id=user.id,
        role=user.role,
    )


class SignDocumentRequest(BaseModel):
    reason: str = "Approved in archi-vite-v2"


@app.post("/api/v1/documents/{document_id}/sign", response_model=DocumentResponse)
def sign_document(
    document_id: UUID,
    payload: SignDocumentRequest = SignDocumentRequest(),
    actor: TokenPayload = Depends(get_current_actor),
    document_repo: DocumentRepositoryPort = Depends(get_document_repo),
    user_repo: UserRepositoryPort = Depends(get_user_repo),
    storage: StoragePort = Depends(get_storage),
    signer: SignaturePort = Depends(get_pdf_signer),
    audit_repo: AuditRepositoryPort = Depends(get_audit_repo),
    webhook_repo: WebhookRepositoryPort = Depends(get_webhook_repo),
    dispatcher: WebhookDispatcherPort = Depends(get_webhook_dispatcher),
) -> DocumentResponse:
    """Digitally sign a PDF document (PAdES) and persist its SHA-256 hash."""
    user = user_repo.get_by_id(actor.tenant_id, actor.user_id)
    signer_email = user.email if user else f"user-{actor.user_id}@tenant"
    use_case = SignDocumentUseCase(document_repo, storage, signer, audit_repo)
    try:
        signed_doc = use_case.execute(
            tenant_id=actor.tenant_id,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            signer_email=signer_email,
            document_id=document_id,
            reason=payload.reason,
        )
    except UnauthorizedActionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    DispatchWebhookEventUseCase(webhook_repo, dispatcher).execute(
        tenant_id=actor.tenant_id,
        event="document.signed",
        payload={
            "document_id": str(signed_doc.id),
            "content_sha256": signed_doc.content_sha256,
        },
    )
    return DocumentResponse.from_domain(signed_doc)

"""SQLAlchemy repository adapters implementing application ports."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.application.ports import SecretCipherPort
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
from app.infrastructure.persistence.models import (
    AuditLogModel,
    BackupRecordModel,
    DocumentChunkModel,
    DocumentModel,
    FolderModel,
    IntegrationConnectionModel,
    SavedViewModel,
    TenantModel,
    UserModel,
    WebhookDeliveryModel,
    WebhookSubscriptionModel,
    WorkflowModel,
    WorkflowStateModel,
    WorkflowTransitionModel,
)


class SqlAlchemyTenantRepository:
    """PostgreSQL adapter for TenantRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: TenantModel) -> Tenant:
        return Tenant(id=row.id, name=row.name, slug=row.slug, created_at=row.created_at)

    def save(self, tenant: Tenant) -> Tenant:
        row = TenantModel(
            id=tenant.id, name=tenant.name, slug=tenant.slug, created_at=tenant.created_at
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def get_by_slug(self, slug: str) -> Tenant | None:
        row = self._session.scalar(select(TenantModel).where(TenantModel.slug == slug))
        return self._to_domain(row) if row else None

    def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        row = self._session.get(TenantModel, tenant_id)
        return self._to_domain(row) if row else None


class SqlAlchemyUserRepository:
    """PostgreSQL adapter for UserRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: UserModel) -> User:
        return User(
            id=row.id,
            tenant_id=row.tenant_id,
            email=row.email,
            password_hash=row.password_hash,
            role=Role(row.role),
            is_active=row.is_active,
            created_at=row.created_at,
        )

    def save(self, user: User) -> User:
        row = UserModel(
            id=user.id,
            tenant_id=user.tenant_id,
            email=user.email,
            password_hash=user.password_hash,
            role=user.role.value,
            is_active=user.is_active,
            created_at=user.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def get_by_email(self, tenant_id: UUID, email: str) -> User | None:
        row = self._session.scalar(
            select(UserModel).where(
                UserModel.tenant_id == tenant_id, UserModel.email == email
            )
        )
        return self._to_domain(row) if row else None

    def get_by_id(self, tenant_id: UUID, user_id: UUID) -> User | None:
        row = self._session.scalar(
            select(UserModel).where(
                UserModel.tenant_id == tenant_id, UserModel.id == user_id
            )
        )
        return self._to_domain(row) if row else None

    def list_by_tenant(self, tenant_id: UUID) -> list[User]:
        rows = self._session.scalars(
            select(UserModel)
            .where(UserModel.tenant_id == tenant_id)
            .order_by(UserModel.created_at.asc())
        ).all()
        return [self._to_domain(row) for row in rows]


class SqlAlchemyFolderRepository:
    """PostgreSQL adapter for FolderRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: FolderModel) -> Folder:
        return Folder(
            id=row.id,
            tenant_id=row.tenant_id,
            name=row.name,
            parent_id=row.parent_id,
            abbreviation=row.abbreviation,
            is_physical_location=row.is_physical_location,
            retention_months=row.retention_months,
            workflow_id=row.workflow_id,
            state_id=row.state_id,
            created_at=row.created_at,
        )

    def save(self, folder: Folder) -> Folder:
        row = FolderModel(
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
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def get_by_id(self, tenant_id: UUID, folder_id: UUID) -> Folder | None:
        row = self._session.scalar(
            select(FolderModel).where(
                FolderModel.tenant_id == tenant_id, FolderModel.id == folder_id
            )
        )
        return self._to_domain(row) if row else None

    def list_by_tenant(self, tenant_id: UUID) -> list[Folder]:
        rows = self._session.scalars(
            select(FolderModel)
            .where(FolderModel.tenant_id == tenant_id)
            .order_by(FolderModel.created_at.asc())
        ).all()
        return [self._to_domain(row) for row in rows]


class SqlAlchemyDocumentRepository:
    """PostgreSQL adapter for DocumentRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: DocumentModel) -> Document:
        return Document(
            id=row.id,
            tenant_id=row.tenant_id,
            folder_id=row.folder_id,
            title=row.title,
            mime_type=row.mime_type,
            storage_key=row.storage_key,
            size_bytes=row.size_bytes,
            source=DocumentSource(row.source),
            external_id=row.external_id,
            workflow_id=row.workflow_id,
            state_id=row.state_id,
            retention_months=row.retention_months,
            physical_location=row.physical_location,
            ai_metadata=row.ai_metadata,
            content_sha256=row.content_sha256,
            signed_at=row.signed_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def save(self, document: Document) -> Document:
        row = self._session.get(DocumentModel, document.id)
        if row is None:
            row = DocumentModel(
                id=document.id,
                tenant_id=document.tenant_id,
                folder_id=document.folder_id,
                title=document.title,
                mime_type=document.mime_type,
                storage_key=document.storage_key,
                size_bytes=document.size_bytes,
                source=document.source.value,
                external_id=document.external_id,
                workflow_id=document.workflow_id,
                state_id=document.state_id,
                retention_months=document.retention_months,
                physical_location=document.physical_location,
                ai_metadata=document.ai_metadata,
                content_sha256=document.content_sha256,
                signed_at=document.signed_at,
                created_at=document.created_at,
                updated_at=document.updated_at,
            )
            self._session.add(row)
        else:
            row.folder_id = document.folder_id
            row.title = document.title
            row.size_bytes = document.size_bytes
            row.workflow_id = document.workflow_id
            row.state_id = document.state_id
            row.retention_months = document.retention_months
            row.physical_location = document.physical_location
            row.ai_metadata = document.ai_metadata
            row.content_sha256 = document.content_sha256
            row.signed_at = document.signed_at
            row.updated_at = document.updated_at
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def get_by_id(self, tenant_id: UUID, document_id: UUID) -> Document | None:
        row = self._session.scalar(
            select(DocumentModel).where(
                DocumentModel.tenant_id == tenant_id, DocumentModel.id == document_id
            )
        )
        return self._to_domain(row) if row else None

    def list_by_tenant(
        self, tenant_id: UUID, folder_id: UUID | None = None
    ) -> list[Document]:
        stmt = select(DocumentModel).where(DocumentModel.tenant_id == tenant_id)
        if folder_id is not None:
            stmt = stmt.where(DocumentModel.folder_id == folder_id)
        rows = self._session.scalars(stmt.order_by(DocumentModel.created_at.desc())).all()
        return [self._to_domain(row) for row in rows]


class SqlAlchemyAuditRepository:
    """PostgreSQL adapter for AuditRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: AuditLogModel) -> AuditLog:
        return AuditLog(
            id=row.id,
            tenant_id=row.tenant_id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            created_at=row.created_at,
        )

    def record(self, entry: AuditLog) -> AuditLog:
        row = AuditLogModel(
            id=entry.id,
            tenant_id=entry.tenant_id,
            actor_user_id=entry.actor_user_id,
            action=entry.action,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            created_at=entry.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def list_by_tenant(self, tenant_id: UUID, limit: int = 50) -> list[AuditLog]:
        rows = self._session.scalars(
            select(AuditLogModel)
            .where(AuditLogModel.tenant_id == tenant_id)
            .order_by(AuditLogModel.created_at.desc())
            .limit(limit)
        ).all()
        return [self._to_domain(row) for row in rows]


class SqlAlchemyIntegrationRepository:
    """PostgreSQL adapter for IntegrationRepositoryPort with at-rest token encryption."""

    def __init__(
        self, session: Session, cipher: SecretCipherPort | None = None
    ) -> None:
        self._session = session
        self._cipher = cipher

    def _encrypt(self, value: str | None) -> str | None:
        if value is None or self._cipher is None:
            return value
        return self._cipher.encrypt(value)

    def _decrypt(self, value: str | None) -> str | None:
        if value is None or self._cipher is None:
            return value
        return self._cipher.decrypt(value)

    def _to_domain(self, row: IntegrationConnectionModel) -> IntegrationConnection:
        return IntegrationConnection(
            id=row.id,
            tenant_id=row.tenant_id,
            provider=DocumentSource(row.provider),
            access_token=self._decrypt(row.access_token) or "",
            base_url=row.base_url,
            refresh_token=self._decrypt(row.refresh_token),
            sync_cursor=row.sync_cursor,
            is_active=row.is_active,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def save(self, connection: IntegrationConnection) -> IntegrationConnection:
        row = self._session.get(IntegrationConnectionModel, connection.id)
        encrypted_access = self._encrypt(connection.access_token) or ""
        encrypted_refresh = self._encrypt(connection.refresh_token)
        if row is None:
            row = IntegrationConnectionModel(
                id=connection.id,
                tenant_id=connection.tenant_id,
                provider=connection.provider.value,
                access_token=encrypted_access,
                base_url=connection.base_url,
                refresh_token=encrypted_refresh,
                sync_cursor=connection.sync_cursor,
                is_active=connection.is_active,
                created_at=connection.created_at,
                updated_at=connection.updated_at,
            )
            self._session.add(row)
        else:
            row.access_token = encrypted_access
            row.base_url = connection.base_url
            row.refresh_token = encrypted_refresh
            row.sync_cursor = connection.sync_cursor
            row.is_active = connection.is_active
            row.updated_at = connection.updated_at
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def get_by_provider(
        self, tenant_id: UUID, provider: DocumentSource
    ) -> IntegrationConnection | None:
        row = self._session.scalar(
            select(IntegrationConnectionModel).where(
                IntegrationConnectionModel.tenant_id == tenant_id,
                IntegrationConnectionModel.provider == provider.value,
            )
        )
        return self._to_domain(row) if row else None

    def list_by_tenant(self, tenant_id: UUID) -> list[IntegrationConnection]:
        rows = self._session.scalars(
            select(IntegrationConnectionModel).where(
                IntegrationConnectionModel.tenant_id == tenant_id
            )
        ).all()
        return [self._to_domain(row) for row in rows]


class SqlAlchemyVectorStore:
    """PostgreSQL + pgvector adapter implementing VectorStorePort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert_chunks(
        self, tenant_id: UUID, document_id: UUID, chunks: list[DocumentChunk]
    ) -> None:
        self._session.execute(
            delete(DocumentChunkModel).where(
                DocumentChunkModel.tenant_id == tenant_id,
                DocumentChunkModel.document_id == document_id,
            )
        )
        for chunk in chunks:
            self._session.add(
                DocumentChunkModel(
                    id=chunk.id,
                    tenant_id=tenant_id,
                    document_id=document_id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    embedding=chunk.embedding,
                    created_at=chunk.created_at,
                )
            )
        self._session.commit()

    def search(
        self, tenant_id: UUID, query_embedding: list[float], limit: int = 5
    ) -> list[SearchResult]:
        distance_expr = DocumentChunkModel.embedding.cosine_distance(query_embedding)
        stmt = (
            select(
                DocumentChunkModel.document_id,
                DocumentModel.title,
                DocumentChunkModel.chunk_index,
                DocumentChunkModel.content,
                (1.0 - distance_expr).label("score"),
            )
            .join(DocumentModel, DocumentModel.id == DocumentChunkModel.document_id)
            .where(DocumentChunkModel.tenant_id == tenant_id)
            .order_by(distance_expr)
            .limit(limit)
        )
        rows = self._session.execute(stmt).all()
        return [
            SearchResult(
                document_id=row.document_id,
                document_title=row.title,
                chunk_index=row.chunk_index,
                content=row.content,
                score=float(row.score),
            )
            for row in rows
        ]


class SqlAlchemyWorkflowRepository:
    """PostgreSQL adapter for WorkflowRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _wf_to_domain(row: WorkflowModel) -> Workflow:
        return Workflow(
            id=row.id,
            tenant_id=row.tenant_id,
            name=row.name,
            description=row.description,
            is_active=row.is_active,
            created_at=row.created_at,
        )

    @staticmethod
    def _state_to_domain(row: WorkflowStateModel) -> WorkflowState:
        return WorkflowState(
            id=row.id,
            tenant_id=row.tenant_id,
            workflow_id=row.workflow_id,
            name=row.name,
            color=row.color,
            sequence=row.sequence,
            applies_to=row.applies_to,
            requires_signature=row.requires_signature,
            created_at=row.created_at,
        )

    @staticmethod
    def _trans_to_domain(row: WorkflowTransitionModel) -> WorkflowTransition:
        return WorkflowTransition(
            id=row.id,
            tenant_id=row.tenant_id,
            workflow_id=row.workflow_id,
            from_state_id=row.from_state_id,
            to_state_id=row.to_state_id,
            created_at=row.created_at,
        )

    def save_workflow(self, workflow: Workflow) -> Workflow:
        row = self._session.get(WorkflowModel, workflow.id)
        if row is None:
            row = WorkflowModel(
                id=workflow.id,
                tenant_id=workflow.tenant_id,
                name=workflow.name,
                description=workflow.description,
                is_active=workflow.is_active,
                created_at=workflow.created_at,
            )
            self._session.add(row)
        else:
            row.name = workflow.name
            row.description = workflow.description
            row.is_active = workflow.is_active
        self._session.commit()
        self._session.refresh(row)
        return self._wf_to_domain(row)

    def list_workflows(
        self, tenant_id: UUID, only_active: bool = False
    ) -> list[Workflow]:
        stmt = select(WorkflowModel).where(WorkflowModel.tenant_id == tenant_id)
        if only_active:
            stmt = stmt.where(WorkflowModel.is_active.is_(True))
        rows = self._session.scalars(stmt.order_by(WorkflowModel.created_at.asc())).all()
        return [self._wf_to_domain(r) for r in rows]

    def get_workflow(self, tenant_id: UUID, workflow_id: UUID) -> Workflow | None:
        row = self._session.scalar(
            select(WorkflowModel).where(
                WorkflowModel.tenant_id == tenant_id, WorkflowModel.id == workflow_id
            )
        )
        return self._wf_to_domain(row) if row else None

    def save_state(self, state: WorkflowState) -> WorkflowState:
        row = WorkflowStateModel(
            id=state.id,
            tenant_id=state.tenant_id,
            workflow_id=state.workflow_id,
            name=state.name,
            color=state.color,
            sequence=state.sequence,
            applies_to=state.applies_to,
            requires_signature=state.requires_signature,
            created_at=state.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._state_to_domain(row)

    def list_states(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowState]:
        stmt = select(WorkflowStateModel).where(WorkflowStateModel.tenant_id == tenant_id)
        if workflow_id is not None:
            stmt = stmt.where(WorkflowStateModel.workflow_id == workflow_id)
        rows = self._session.scalars(stmt.order_by(WorkflowStateModel.sequence.asc())).all()
        return [self._state_to_domain(r) for r in rows]

    def save_transition(self, transition: WorkflowTransition) -> WorkflowTransition:
        row = WorkflowTransitionModel(
            id=transition.id,
            tenant_id=transition.tenant_id,
            workflow_id=transition.workflow_id,
            from_state_id=transition.from_state_id,
            to_state_id=transition.to_state_id,
            created_at=transition.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._trans_to_domain(row)

    def list_transitions(
        self, tenant_id: UUID, workflow_id: UUID | None = None
    ) -> list[WorkflowTransition]:
        stmt = select(WorkflowTransitionModel).where(
            WorkflowTransitionModel.tenant_id == tenant_id
        )
        if workflow_id is not None:
            stmt = stmt.where(WorkflowTransitionModel.workflow_id == workflow_id)
        rows = self._session.scalars(stmt).all()
        return [self._trans_to_domain(r) for r in rows]


class SqlAlchemyBackupRepository:
    """PostgreSQL adapter for BackupRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: BackupRecordModel) -> BackupRecord:
        return BackupRecord(
            id=row.id,
            tenant_id=row.tenant_id,
            backup_type=row.backup_type,
            storage_key=row.storage_key,
            size_bytes=row.size_bytes,
            status=row.status,
            created_at=row.created_at,
        )

    def save(self, record: BackupRecord) -> BackupRecord:
        row = BackupRecordModel(
            id=record.id,
            tenant_id=record.tenant_id,
            backup_type=record.backup_type,
            storage_key=record.storage_key,
            size_bytes=record.size_bytes,
            status=record.status,
            created_at=record.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def list_by_tenant(self, tenant_id: UUID) -> list[BackupRecord]:
        rows = self._session.scalars(
            select(BackupRecordModel)
            .where(BackupRecordModel.tenant_id == tenant_id)
            .order_by(BackupRecordModel.created_at.desc())
        ).all()
        return [self._to_domain(r) for r in rows]


class SqlAlchemySavedViewRepository:
    """PostgreSQL adapter for SavedViewRepositoryPort."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: SavedViewModel) -> SavedView:
        return SavedView(
            id=row.id,
            tenant_id=row.tenant_id,
            user_id=row.user_id,
            name=row.name,
            config_json=row.config_json,
            created_at=row.created_at,
        )

    def save(self, view: SavedView) -> SavedView:
        row = SavedViewModel(
            id=view.id,
            tenant_id=view.tenant_id,
            user_id=view.user_id,
            name=view.name,
            config_json=view.config_json,
            created_at=view.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def list_by_user(self, tenant_id: UUID, user_id: UUID) -> list[SavedView]:
        rows = self._session.scalars(
            select(SavedViewModel)
            .where(
                SavedViewModel.tenant_id == tenant_id,
                SavedViewModel.user_id == user_id,
            )
            .order_by(SavedViewModel.created_at.desc())
        ).all()
        return [self._to_domain(r) for r in rows]

    def delete(self, tenant_id: UUID, user_id: UUID, view_id: UUID) -> bool:
        row = self._session.scalar(
            select(SavedViewModel).where(
                SavedViewModel.tenant_id == tenant_id,
                SavedViewModel.user_id == user_id,
                SavedViewModel.id == view_id,
            )
        )
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True


class SqlAlchemyWebhookRepository:
    """PostgreSQL adapter for WebhookRepositoryPort with encrypted HMAC secrets."""

    def __init__(
        self, session: Session, cipher: SecretCipherPort | None = None
    ) -> None:
        self._session = session
        self._cipher = cipher

    def _to_sub(self, row: WebhookSubscriptionModel) -> WebhookSubscription:
        secret = (
            self._cipher.decrypt(row.secret_encrypted)
            if self._cipher
            else row.secret_encrypted
        )
        return WebhookSubscription(
            id=row.id,
            tenant_id=row.tenant_id,
            url=row.url,
            secret=secret,
            events=list(row.events or []),
            is_active=row.is_active,
            created_at=row.created_at,
        )

    @staticmethod
    def _to_delivery(row: WebhookDeliveryModel) -> WebhookDelivery:
        return WebhookDelivery(
            id=row.id,
            tenant_id=row.tenant_id,
            subscription_id=row.subscription_id,
            event=row.event,
            status_code=row.status_code,
            success=row.success,
            response_body=row.response_body,
            created_at=row.created_at,
        )

    def save_subscription(self, sub: WebhookSubscription) -> WebhookSubscription:
        encrypted = self._cipher.encrypt(sub.secret) if self._cipher else sub.secret
        row = WebhookSubscriptionModel(
            id=sub.id,
            tenant_id=sub.tenant_id,
            url=sub.url,
            secret_encrypted=encrypted,
            events=sub.events,
            is_active=sub.is_active,
            created_at=sub.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_sub(row)

    def list_subscriptions(self, tenant_id: UUID) -> list[WebhookSubscription]:
        rows = self._session.scalars(
            select(WebhookSubscriptionModel)
            .where(WebhookSubscriptionModel.tenant_id == tenant_id)
            .order_by(WebhookSubscriptionModel.created_at.desc())
        ).all()
        return [self._to_sub(r) for r in rows]

    def record_delivery(self, delivery: WebhookDelivery) -> WebhookDelivery:
        row = WebhookDeliveryModel(
            id=delivery.id,
            tenant_id=delivery.tenant_id,
            subscription_id=delivery.subscription_id,
            event=delivery.event,
            status_code=delivery.status_code,
            success=delivery.success,
            response_body=delivery.response_body,
            created_at=delivery.created_at,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_delivery(row)

    def list_deliveries(self, tenant_id: UUID, limit: int = 50) -> list[WebhookDelivery]:
        rows = self._session.scalars(
            select(WebhookDeliveryModel)
            .where(WebhookDeliveryModel.tenant_id == tenant_id)
            .order_by(WebhookDeliveryModel.created_at.desc())
            .limit(limit)
        ).all()
        return [self._to_delivery(r) for r in rows]

"""Idempotent seed script populating a sample commercial workspace in PostgreSQL."""

from app.application.use_cases.ai import IndexDocumentUseCase
from app.domain.entities import AuditLog, Document, DocumentSource, Folder, Role, Tenant, User
from app.infrastructure.ai.embedder import DeterministicHashEmbedder
from app.infrastructure.ai.text_extractor import DefaultTextExtractor
from app.infrastructure.config import get_settings
from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.repositories import (
    SqlAlchemyAuditRepository,
    SqlAlchemyDocumentRepository,
    SqlAlchemyFolderRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
    SqlAlchemyVectorStore,
)
from app.infrastructure.security.auth_adapters import BcryptPasswordHasher
from app.infrastructure.storage.local_storage import LocalStorageAdapter


def run_seed() -> None:
    """Create sample tenant, users, folder hierarchy, documents, and pgvector embeddings."""
    settings = get_settings()
    hasher = BcryptPasswordHasher()
    storage = LocalStorageAdapter(settings.storage_base_path)
    extractor = DefaultTextExtractor()
    embedder = DeterministicHashEmbedder()

    with SessionLocal() as db:
        tenant_repo = SqlAlchemyTenantRepository(db)
        user_repo = SqlAlchemyUserRepository(db)
        folder_repo = SqlAlchemyFolderRepository(db)
        doc_repo = SqlAlchemyDocumentRepository(db)
        audit_repo = SqlAlchemyAuditRepository(db)
        vector_store = SqlAlchemyVectorStore(db)

        existing = tenant_repo.get_by_slug("acme")
        if existing is not None:
            tenant = existing
            if doc_repo.list_by_tenant(tenant.id):
                print(f"Seed skipped: tenant 'acme' ({tenant.id}) already has documents.")
                return
            admin = user_repo.get_by_email(tenant.id, "admin@acme.com") or user_repo.list_by_tenant(tenant.id)[0]
        else:
            tenant = tenant_repo.save(Tenant(name="Acme Corp", slug="acme"))
            admin = user_repo.save(
                User(
                    tenant_id=tenant.id,
                    email="admin@acme.com",
                    password_hash=hasher.hash("password123"),
                    role=Role.ADMIN,
                )
            )

        if user_repo.get_by_email(tenant.id, "editor@acme.com") is None:
            user_repo.save(
                User(
                    tenant_id=tenant.id,
                    email="editor@acme.com",
                    password_hash=hasher.hash("password123"),
                    role=Role.EDITOR,
                )
            )
        if user_repo.get_by_email(tenant.id, "viewer@acme.com") is None:
            user_repo.save(
                User(
                    tenant_id=tenant.id,
                    email="viewer@acme.com",
                    password_hash=hasher.hash("password123"),
                    role=Role.VIEWER,
                )
            )

        f_legal = folder_repo.save(Folder(tenant_id=tenant.id, name="Legal & Contratos"))
        f_contratos = folder_repo.save(
            Folder(tenant_id=tenant.id, name="Contratos 2026", parent_id=f_legal.id)
        )
        f_finanzas = folder_repo.save(Folder(tenant_id=tenant.id, name="Finanzas"))
        f_facturas = folder_repo.save(
            Folder(tenant_id=tenant.id, name="Facturación", parent_id=f_finanzas.id)
        )
        f_ing = folder_repo.save(Folder(tenant_id=tenant.id, name="Ingeniería & Arquitectura"))

        samples = [
            (
                f_contratos.id,
                "nda_acuerdo_confidencialidad.txt",
                "text/plain",
                DocumentSource.LOCAL,
                (
                    "ACUERDO DE CONFIDENCIALIDAD (NDA) 2026\n"
                    "Entre Acme Corp y el Proveedor Tecnológico se acuerda estricta reserva sobre "
                    "propiedad intelectual, credenciales OAuth2, tokens de Google Drive y datos "
                    "aislados por tenant en la plataforma archi-vite-v2."
                ),
            ),
            (
                f_facturas.id,
                "presupuesto_q1_2026.txt",
                "text/plain",
                DocumentSource.GOOGLE_DRIVE,
                (
                    "PRESUPUESTO OPERATIVO Q1 2026\n"
                    "Infraestructura Cloud y PostgreSQL pgvector: USD 420.\n"
                    "Workers Redis para OCR e indexación semántica IA: USD 180.\n"
                    "Licencias de conectores DMS externos: USD 250."
                ),
            ),
            (
                f_ing.id,
                "arquitectura_hexagonal_v2.txt",
                "text/plain",
                DocumentSource.LOCAL,
                (
                    "GUÍA DE ARQUITECTURA HEXAGONAL - ARCHI-VITE-V2\n"
                    "El dominio puro (Tenant, User, Folder, Document) no importa frameworks HTTP ni ORM. "
                    "Los puertos DmsProviderPort y VectorStorePort desacoplan Google Drive, WebDAV y pgvector."
                ),
            ),
            (
                f_legal.id,
                "politica_retencion_documental.json",
                "application/json",
                DocumentSource.EXTERNAL_DMS,
                (
                    '{\n'
                    '  "politica": "retencion_comercial_2026",\n'
                    '  "contratos_meses": 60,\n'
                    '  "facturas_meses": 84,\n'
                    '  "auditoria_inmutable": true\n'
                    '}'
                ),
            ),
        ]

        index_uc = IndexDocumentUseCase(
            document_repo=doc_repo,
            storage=storage,
            extractor=extractor,
            embedder=embedder,
            vector_store=vector_store,
            audit_repo=audit_repo,
        )

        for folder_id, title, mime_type, source, body in samples:
            raw = body.encode("utf-8")
            doc = Document(
                tenant_id=tenant.id,
                folder_id=folder_id,
                title=title,
                mime_type=mime_type,
                storage_key=f"{tenant.id}/seed/{title}",
                size_bytes=len(raw),
                source=source,
            )
            storage.put_object(doc.storage_key, raw, mime_type)
            saved = doc_repo.save(doc)
            audit_repo.record(
                AuditLog(
                    tenant_id=tenant.id,
                    actor_user_id=admin.id,
                    action="document.uploaded",
                    resource_type="document",
                    resource_id=saved.id,
                )
            )
            index_uc.execute(tenant_id=tenant.id, document_id=saved.id, actor_user_id=admin.id)

        print(f"Seeded tenant 'acme' ({tenant.id}) with {len(samples)} indexed documents.")


if __name__ == "__main__":
    run_seed()

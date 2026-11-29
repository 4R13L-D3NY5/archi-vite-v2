"""Tests for workflow state machine, CSV/Excel import, reports, and backups."""

from pathlib import Path
from uuid import uuid4

import pytest

from app.application.use_cases.admin_tools import CreateBackupUseCase, ImportHierarchyUseCase
from app.application.use_cases.workflow import (
    CreateStateCommand,
    CreateTransitionCommand,
    CreateWorkflowStateUseCase,
    CreateWorkflowTransitionUseCase,
    TransitionDocumentStateUseCase,
)
from app.domain.entities import Document, Role
from app.domain.exceptions import ValidationError
from app.infrastructure.persistence.in_memory import (
    InMemoryAuditRepository,
    InMemoryBackupRepository,
    InMemoryDocumentRepository,
    InMemoryFolderRepository,
    InMemoryWorkflowRepository,
)
from app.infrastructure.storage.local_storage import LocalStorageAdapter


def test_workflow_state_and_transition_enforcement() -> None:
    tenant_id = uuid4()
    actor_id = uuid4()
    doc_repo = InMemoryDocumentRepository()
    wf_repo = InMemoryWorkflowRepository()
    audit_repo = InMemoryAuditRepository()

    s1 = CreateWorkflowStateUseCase(wf_repo).execute(
        CreateStateCommand(tenant_id=tenant_id, actor_role=Role.ADMIN, name="Borrador", sequence=1)
    )
    s2 = CreateWorkflowStateUseCase(wf_repo).execute(
        CreateStateCommand(tenant_id=tenant_id, actor_role=Role.ADMIN, name="Revisión", sequence=2)
    )
    s3 = CreateWorkflowStateUseCase(wf_repo).execute(
        CreateStateCommand(tenant_id=tenant_id, actor_role=Role.ADMIN, name="Aprobado", sequence=3)
    )
    CreateWorkflowTransitionUseCase(wf_repo).execute(
        CreateTransitionCommand(tenant_id=tenant_id, actor_role=Role.ADMIN, from_state_id=s1.id, to_state_id=s2.id)
    )

    doc = doc_repo.save(
        Document(
            tenant_id=tenant_id,
            title="contrato.pdf",
            mime_type="application/pdf",
            storage_key="k1",
            size_bytes=100,
            state_id=s1.id,
        )
    )

    trans_uc = TransitionDocumentStateUseCase(doc_repo, wf_repo, audit_repo)
    with pytest.raises(ValidationError):
        trans_uc.execute(tenant_id, actor_id, Role.EDITOR, doc.id, s3.id)

    updated = trans_uc.execute(tenant_id, actor_id, Role.EDITOR, doc.id, s2.id)
    assert updated.state_id == s2.id


def test_csv_import_and_backup_snapshot(tmp_path: Path) -> None:
    tenant_id = uuid4()
    actor_id = uuid4()
    folder_repo = InMemoryFolderRepository()
    doc_repo = InMemoryDocumentRepository()
    backup_repo = InMemoryBackupRepository()
    storage = LocalStorageAdapter(tmp_path)

    csv_data = b"nombre,padre,retencion_meses,ubicacion_fisica\nRRHH,,24,false\nContratos RRHH,RRHH,60,true\n"
    created = ImportHierarchyUseCase(folder_repo).execute(
        tenant_id, actor_id, Role.ADMIN, "estructura.csv", csv_data
    )
    assert created == 2
    folders = folder_repo.list_by_tenant(tenant_id)
    assert any(f.name == "Contratos RRHH" and f.retention_months == 60 and f.is_physical_location for f in folders)

    rec = CreateBackupUseCase(folder_repo, doc_repo, backup_repo, storage).execute(
        tenant_id, actor_id, Role.ADMIN, "full"
    )
    assert rec.size_bytes > 0
    assert len(backup_repo.list_by_tenant(tenant_id)) == 1

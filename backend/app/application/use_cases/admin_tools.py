"""Bulk Excel/CSV import, reporting, and backup use cases."""

import csv
import io
import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from openpyxl import load_workbook

from app.application.ports import (
    AuditRepositoryPort,
    BackupRepositoryPort,
    DocumentRepositoryPort,
    FolderRepositoryPort,
    StoragePort,
)
from app.domain.entities import AuditLog, BackupRecord, Folder, Role
from app.domain.exceptions import UnauthorizedActionError, ValidationError


class ImportHierarchyUseCase:
    """Import folder hierarchies from CSV or XLSX spreadsheets."""

    _ALLOWED_ROLES = {Role.ADMIN, Role.EDITOR}

    def __init__(
        self,
        folder_repo: FolderRepositoryPort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._folder_repo = folder_repo
        self._audit_repo = audit_repo

    def execute(
        self,
        tenant_id: UUID,
        actor_user_id: UUID,
        actor_role: Role,
        filename: str,
        content: bytes,
    ) -> int:
        if actor_role not in self._ALLOWED_ROLES:
            raise UnauthorizedActionError("Insufficient permissions to import structure.")

        rows: list[tuple[str, str | None, int | None, bool]] = []
        lower = filename.lower()
        if lower.endswith(".xlsx"):
            wb = load_workbook(io.BytesIO(content), read_only=True)
            ws = wb.active
            for idx, row in enumerate(ws.iter_rows(values_only=True)):
                if idx == 0 or not row or not row[0]:
                    continue
                name = str(row[0]).strip()
                parent = str(row[1]).strip() if len(row) > 1 and row[1] else None
                ret = int(row[2]) if len(row) > 2 and row[2] is not None else None
                phys = bool(row[3]) if len(row) > 3 and row[3] is not None else False
                rows.append((name, parent, ret, phys))
        elif lower.endswith(".csv"):
            reader = csv.reader(io.StringIO(content.decode("utf-8", errors="replace")))
            for idx, row in enumerate(reader):
                if idx == 0 or not row or not row[0].strip():
                    continue
                name = row[0].strip()
                parent = row[1].strip() if len(row) > 1 and row[1].strip() else None
                ret = int(row[2]) if len(row) > 2 and row[2].strip() else None
                phys = row[3].strip().lower() in {"true", "1", "si", "yes"} if len(row) > 3 else False
                rows.append((name, parent, ret, phys))
        else:
            raise ValidationError("Only .xlsx and .csv files are supported.")

        existing_by_name = {
            f.name.lower(): f for f in self._folder_repo.list_by_tenant(tenant_id)
        }
        created_count = 0
        for name, parent_name, retention, is_physical in rows:
            if name.lower() in existing_by_name:
                continue
            parent_id = (
                existing_by_name[parent_name.lower()].id
                if parent_name and parent_name.lower() in existing_by_name
                else None
            )
            saved = self._folder_repo.save(
                Folder(
                    tenant_id=tenant_id,
                    name=name,
                    parent_id=parent_id,
                    retention_months=retention,
                    is_physical_location=is_physical,
                )
            )
            existing_by_name[name.lower()] = saved
            created_count += 1

        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=tenant_id,
                    actor_user_id=actor_user_id,
                    action="hierarchy.imported",
                    resource_type="folder",
                    resource_id=tenant_id,
                )
            )
        return created_count


class CreateBackupUseCase:
    """Create a tenant-scoped JSON metadata snapshot in StoragePort."""

    def __init__(
        self,
        folder_repo: FolderRepositoryPort,
        document_repo: DocumentRepositoryPort,
        backup_repo: BackupRepositoryPort,
        storage: StoragePort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._folder_repo = folder_repo
        self._document_repo = document_repo
        self._backup_repo = backup_repo
        self._storage = storage
        self._audit_repo = audit_repo

    def execute(
        self,
        tenant_id: UUID,
        actor_user_id: UUID,
        actor_role: Role,
        backup_type: str = "full",
    ) -> BackupRecord:
        if actor_role != Role.ADMIN:
            raise UnauthorizedActionError("Only ADMIN users can create backups.")

        folders = self._folder_repo.list_by_tenant(tenant_id)
        docs = self._document_repo.list_by_tenant(tenant_id)
        snapshot = {
            "tenant_id": str(tenant_id),
            "backup_type": backup_type,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "folders": [{"id": str(f.id), "name": f.name} for f in folders],
            "documents": [
                {"id": str(d.id), "title": d.title, "size_bytes": d.size_bytes, "source": d.source.value}
                for d in docs
            ],
        }
        raw = json.dumps(snapshot, indent=2).encode("utf-8")
        backup_id = uuid4()
        key = self._storage.put_object(
            f"{tenant_id}/backups/{backup_id}.json", raw, "application/json"
        )
        record = self._backup_repo.save(
            BackupRecord(
                id=backup_id,
                tenant_id=tenant_id,
                backup_type=backup_type,
                storage_key=key,
                size_bytes=len(raw),
            )
        )
        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=tenant_id,
                    actor_user_id=actor_user_id,
                    action="backup.created",
                    resource_type="backup",
                    resource_id=record.id,
                )
            )
        return record

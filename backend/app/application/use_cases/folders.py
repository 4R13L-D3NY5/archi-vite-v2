"""Folder management use cases."""

from dataclasses import dataclass
from uuid import UUID

from app.application.ports import AuditRepositoryPort, FolderRepositoryPort
from app.domain.entities import AuditLog, Folder, Role
from app.domain.exceptions import EntityNotFoundError, UnauthorizedActionError


@dataclass(frozen=True)
class CreateFolderCommand:
    """Input for creating a tenant-scoped folder."""

    tenant_id: UUID
    actor_user_id: UUID
    actor_role: Role
    name: str
    parent_id: UUID | None = None
    abbreviation: str | None = None
    is_physical_location: bool = False
    retention_months: int | None = None


class CreateFolderUseCase:
    """Create a folder inside a tenant workspace (ADMIN or EDITOR)."""

    _ALLOWED_ROLES = {Role.ADMIN, Role.EDITOR}

    def __init__(
        self,
        folder_repo: FolderRepositoryPort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._folder_repo = folder_repo
        self._audit_repo = audit_repo

    def execute(self, command: CreateFolderCommand) -> Folder:
        if command.actor_role not in self._ALLOWED_ROLES:
            raise UnauthorizedActionError(
                f"Role '{command.actor_role.value}' cannot create folders."
            )
        if command.parent_id is not None:
            parent = self._folder_repo.get_by_id(command.tenant_id, command.parent_id)
            if parent is None:
                raise EntityNotFoundError(
                    f"Parent folder {command.parent_id} not found."
                )

        folder = self._folder_repo.save(
            Folder(
                tenant_id=command.tenant_id,
                name=command.name.strip(),
                parent_id=command.parent_id,
                abbreviation=command.abbreviation,
                is_physical_location=command.is_physical_location,
                retention_months=command.retention_months,
            )
        )
        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=command.tenant_id,
                    actor_user_id=command.actor_user_id,
                    action="folder.created",
                    resource_type="folder",
                    resource_id=folder.id,
                )
            )
        return folder

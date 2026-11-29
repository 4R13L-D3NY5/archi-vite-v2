"""Workflow state machine use cases."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from app.application.ports import (
    AuditRepositoryPort,
    DocumentRepositoryPort,
    WorkflowRepositoryPort,
)
from app.domain.entities import (
    AuditLog,
    Document,
    Role,
    WorkflowState,
    WorkflowTransition,
)
from app.domain.exceptions import EntityNotFoundError, UnauthorizedActionError, ValidationError


@dataclass(frozen=True)
class CreateStateCommand:
    tenant_id: UUID
    actor_role: Role
    name: str
    color: str = "#a855f7"
    sequence: int = 1
    applies_to: str = "both"


@dataclass(frozen=True)
class CreateTransitionCommand:
    tenant_id: UUID
    actor_role: Role
    from_state_id: UUID
    to_state_id: UUID


class CreateWorkflowStateUseCase:
    """Create a workflow state (ADMIN only)."""

    def __init__(self, workflow_repo: WorkflowRepositoryPort) -> None:
        self._workflow_repo = workflow_repo

    def execute(self, command: CreateStateCommand) -> WorkflowState:
        if command.actor_role != Role.ADMIN:
            raise UnauthorizedActionError("Only ADMIN users can create workflow states.")
        return self._workflow_repo.save_state(
            WorkflowState(
                tenant_id=command.tenant_id,
                name=command.name.strip(),
                color=command.color,
                sequence=command.sequence,
                applies_to=command.applies_to,
            )
        )


class CreateWorkflowTransitionUseCase:
    """Define an allowed transition between two workflow states (ADMIN only)."""

    def __init__(self, workflow_repo: WorkflowRepositoryPort) -> None:
        self._workflow_repo = workflow_repo

    def execute(self, command: CreateTransitionCommand) -> WorkflowTransition:
        if command.actor_role != Role.ADMIN:
            raise UnauthorizedActionError("Only ADMIN users can create transitions.")
        if command.from_state_id == command.to_state_id:
            raise ValidationError("from_state_id and to_state_id must differ.")
        return self._workflow_repo.save_transition(
            WorkflowTransition(
                tenant_id=command.tenant_id,
                from_state_id=command.from_state_id,
                to_state_id=command.to_state_id,
            )
        )


class TransitionDocumentStateUseCase:
    """Move a document to a target workflow state (ADMIN or EDITOR)."""

    _ALLOWED_ROLES = {Role.ADMIN, Role.EDITOR}

    def __init__(
        self,
        document_repo: DocumentRepositoryPort,
        workflow_repo: WorkflowRepositoryPort,
        audit_repo: AuditRepositoryPort | None = None,
    ) -> None:
        self._document_repo = document_repo
        self._workflow_repo = workflow_repo
        self._audit_repo = audit_repo

    def execute(
        self,
        tenant_id: UUID,
        actor_user_id: UUID,
        actor_role: Role,
        document_id: UUID,
        target_state_id: UUID,
    ) -> Document:
        if actor_role not in self._ALLOWED_ROLES:
            raise UnauthorizedActionError("Insufficient permissions to change state.")

        doc = self._document_repo.get_by_id(tenant_id, document_id)
        if doc is None:
            raise EntityNotFoundError("Document not found.")

        states = {s.id for s in self._workflow_repo.list_states(tenant_id)}
        if target_state_id not in states:
            raise EntityNotFoundError("Target workflow state not found.")

        transitions = self._workflow_repo.list_transitions(tenant_id)
        if doc.state_id is not None and transitions:
            allowed = any(
                t.from_state_id == doc.state_id and t.to_state_id == target_state_id
                for t in transitions
            )
            if not allowed:
                raise ValidationError("Transition not allowed by workflow rules.")

        doc.state_id = target_state_id
        doc.updated_at = datetime.now(timezone.utc)
        saved = self._document_repo.save(doc)

        if self._audit_repo is not None:
            self._audit_repo.record(
                AuditLog(
                    tenant_id=tenant_id,
                    actor_user_id=actor_user_id,
                    action="document.state_changed",
                    resource_type="document",
                    resource_id=saved.id,
                )
            )
        return saved

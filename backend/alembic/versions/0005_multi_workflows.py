"""Support multiple concurrent active workflows per tenant."""

from datetime import datetime, timezone
from uuid import uuid4

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workflows_tenant", "workflows", ["tenant_id"])

    op.add_column(
        "workflow_states",
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "workflow_transitions",
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "folders",
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # Backfill existing states/transitions into a default workflow per tenant
    conn = op.get_bind()
    tenant_rows = conn.execute(
        sa.text("SELECT DISTINCT tenant_id FROM workflow_states")
    ).fetchall()
    now = datetime.now(timezone.utc)
    for (tenant_id,) in tenant_rows:
        wf_id = uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO workflows (id, tenant_id, name, description, is_active, created_at) "
                "VALUES (:id, :tenant_id, :name, :desc, true, :created_at)"
            ),
            {
                "id": wf_id,
                "tenant_id": tenant_id,
                "name": "Flujo Principal",
                "desc": "Flujo migrado automáticamente",
                "created_at": now,
            },
        )
        conn.execute(
            sa.text(
                "UPDATE workflow_states SET workflow_id = :wf_id WHERE tenant_id = :tenant_id"
            ),
            {"wf_id": wf_id, "tenant_id": tenant_id},
        )
        conn.execute(
            sa.text(
                "UPDATE workflow_transitions SET workflow_id = :wf_id WHERE tenant_id = :tenant_id"
            ),
            {"wf_id": wf_id, "tenant_id": tenant_id},
        )

    op.alter_column("workflow_states", "workflow_id", nullable=False)
    op.alter_column("workflow_transitions", "workflow_id", nullable=False)


def downgrade() -> None:
    op.drop_column("documents", "workflow_id")
    op.drop_column("folders", "workflow_id")
    op.drop_column("workflow_transitions", "workflow_id")
    op.drop_column("workflow_states", "workflow_id")
    op.drop_index("ix_workflows_tenant", table_name="workflows")
    op.drop_table("workflows")

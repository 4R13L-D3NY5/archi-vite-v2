"""Add workflow states/transitions, retention/physical fields, and backup_records."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workflow_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("color", sa.String(length=32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("applies_to", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workflow_states_tenant", "workflow_states", ["tenant_id"])

    op.create_table(
        "workflow_transitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "from_state_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_states.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_state_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_states.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workflow_transitions_tenant", "workflow_transitions", ["tenant_id"])

    op.create_table(
        "backup_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("backup_type", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_backup_records_tenant", "backup_records", ["tenant_id"])

    op.add_column("folders", sa.Column("abbreviation", sa.String(length=32), nullable=True))
    op.add_column(
        "folders",
        sa.Column("is_physical_location", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column("folders", sa.Column("retention_months", sa.Integer(), nullable=True))
    op.add_column(
        "folders",
        sa.Column(
            "state_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_states.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "state_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_states.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("documents", sa.Column("retention_months", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("physical_location", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "physical_location")
    op.drop_column("documents", "retention_months")
    op.drop_column("documents", "state_id")
    op.drop_column("folders", "state_id")
    op.drop_column("folders", "retention_months")
    op.drop_column("folders", "is_physical_location")
    op.drop_column("folders", "abbreviation")
    op.drop_index("ix_backup_records_tenant", table_name="backup_records")
    op.drop_table("backup_records")
    op.drop_index("ix_workflow_transitions_tenant", table_name="workflow_transitions")
    op.drop_table("workflow_transitions")
    op.drop_index("ix_workflow_states_tenant", table_name="workflow_states")
    op.drop_table("workflow_states")

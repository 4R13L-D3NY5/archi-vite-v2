"""Add digital signature columns to documents and requires_signature to workflow_states."""

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("content_sha256", sa.String(length=64), nullable=True))
    op.add_column("documents", sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "workflow_states",
        sa.Column("requires_signature", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("workflow_states", "requires_signature")
    op.drop_column("documents", "signed_at")
    op.drop_column("documents", "content_sha256")

"""Repair databases stamped 0003 before task admission was finalized."""
from alembic import op, context
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    if context.is_offline_mode():
        # Fresh SQL installs receive the column from 0003. Schema repair needs inspection.
        return
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("runs")}
    if "active_owner" not in columns:
        op.add_column("runs", sa.Column("active_owner", sa.String(36), nullable=True))
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("runs")}
    if "uq_runs_active_owner" not in indexes:
        op.create_index("uq_runs_active_owner", "runs", ["active_owner"], unique=True)


def downgrade():
    # This column belongs to 0003 and must remain when downgrading to it.
    pass

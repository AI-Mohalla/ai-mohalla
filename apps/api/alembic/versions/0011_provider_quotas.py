"""DB-backed fixed-window provider quota counters."""
from alembic import context, op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def _ensure_table(name, *definitions):
    if context.is_offline_mode():
        return op.create_table(name, *definitions)
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(name):
        return op.create_table(name, *definitions)
    expected = sa.Table(name, sa.MetaData(), *definitions)
    actual = {column["name"]: column for column in inspector.get_columns(name)}
    if not set(expected.columns.keys()).issubset(actual):
        raise RuntimeError(f"Migration 0011 found incompatible columns in {name}.")


def upgrade():
    _ensure_table(
        "provider_quotas",
        sa.Column("provider_key", sa.String(64), primary_key=True),
        sa.Column("window", sa.String(32), primary_key=True),
        sa.Column("calls", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade():
    op.drop_table("provider_quotas")

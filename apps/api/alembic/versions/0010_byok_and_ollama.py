"""User BYOK provider credentials and local Ollama configuration."""
from alembic import context, op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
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
        raise RuntimeError(f"Migration 0010 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    _ensure_table(
        "user_provider_configs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("key_hint", sa.String(32), nullable=True),
        sa.Column("base_url", sa.String(512), nullable=True),
        sa.Column("custom_models", sa.JSON(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("validation_status", sa.String(32), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "provider_key", name="uq_user_provider_key"),
    )
    _ensure_index("ix_user_provider_configs_user_id", "user_provider_configs", ["user_id"])


def downgrade():
    op.drop_table("user_provider_configs")

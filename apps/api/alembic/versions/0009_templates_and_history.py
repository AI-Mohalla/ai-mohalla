"""Dedicated workflow_templates catalog separated from user workflows."""
from alembic import context, op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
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
        raise RuntimeError(f"Migration 0009 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    _ensure_table(
        "workflow_templates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("slug", sa.String(64), unique=True, nullable=False),
        sa.Column("owner_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("use_case", sa.Text(), nullable=False),
        sa.Column("complexity", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("visibility", sa.String(32), nullable=False),
        sa.Column("required_inputs", sa.JSON(), nullable=False),
        sa.Column("recommended_models", sa.JSON(), nullable=False),
        sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("graph_json", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_workflow_templates_slug", "workflow_templates", ["slug"], unique=True)
    _ensure_index("ix_workflow_templates_owner_user_id", "workflow_templates", ["owner_user_id"])


def downgrade():
    op.drop_table("workflow_templates")

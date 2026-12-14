"""Centralized model registry and persistent multi-turn chat sessions/messages."""
from alembic import context, op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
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
        raise RuntimeError(f"Migration 0006 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    _ensure_table(
        "model_registry",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("supported_tasks", sa.JSON(), nullable=False),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("modalities", sa.JSON(), nullable=False),
        sa.Column("context_window", sa.Integer(), nullable=False),
        sa.Column("supports_tools", sa.Boolean(), nullable=False),
        sa.Column("input_cost_per_1m_usd", sa.Float(), nullable=False),
        sa.Column("output_cost_per_1m_usd", sa.Float(), nullable=False),
        sa.Column("avg_latency_ms", sa.Integer(), nullable=False),
        sa.Column("quality_tier", sa.Integer(), nullable=False),
        sa.Column("cost_tier", sa.Integer(), nullable=False),
        sa.Column("latency_tier", sa.Integer(), nullable=False),
        sa.Column("min_plan_tier", sa.String(32), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
    )
    _ensure_table(
        "chat_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("default_preference", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])
    _ensure_table(
        "chat_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("chat_sessions.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("preference", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("routing_decision", sa.JSON(), nullable=True),
        sa.Column("execution_trace", sa.JSON(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column("credits_used", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])
    _ensure_index("ix_chat_messages_user_id", "chat_messages", ["user_id"])


def downgrade():
    for name in ("chat_messages", "chat_sessions", "model_registry"):
        op.drop_table(name)

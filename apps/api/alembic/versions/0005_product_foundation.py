"""Product foundation: configurable plans, user subscriptions, credit balances, and usage records."""
from alembic import context, op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _ensure_table(name, *definitions):
    """Adopt matching development create_all tables without discarding records."""
    if context.is_offline_mode():
        return op.create_table(name, *definitions)
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(name):
        return op.create_table(name, *definitions)

    expected = sa.Table(name, sa.MetaData(), *definitions)
    actual = {column["name"]: column for column in inspector.get_columns(name)}
    if not set(expected.columns.keys()).issubset(actual):
        raise RuntimeError(f"Migration 0005 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    _ensure_table(
        "subscription_plans",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("monthly_credits", sa.Integer(), nullable=False),
        sa.Column("price_inr_paise", sa.Integer(), nullable=False),
        sa.Column("features", sa.JSON(), nullable=False),
        sa.Column("limits", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    )
    _ensure_table(
        "user_subscriptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("plan_id", sa.String(32), sa.ForeignKey("subscription_plans.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("gateway", sa.String(32), nullable=False),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_user_subscriptions_user_id", "user_subscriptions", ["user_id"], unique=True)
    _ensure_table(
        "credit_balances",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("monthly_remaining", sa.Integer(), nullable=False),
        sa.Column("purchased_remaining", sa.Integer(), nullable=False),
        sa.Column("monthly_allowance", sa.Integer(), nullable=False),
        sa.Column("last_reset_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_table(
        "usage_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("provider_key", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("credits_charged", sa.Integer(), nullable=False),
        sa.Column("is_finalized", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_usage_records_user_id", "usage_records", ["user_id"])
    _ensure_index("ix_usage_records_source_id", "usage_records", ["source_id"])


def downgrade():
    for name in ("usage_records", "credit_balances", "user_subscriptions", "subscription_plans"):
        op.drop_table(name)

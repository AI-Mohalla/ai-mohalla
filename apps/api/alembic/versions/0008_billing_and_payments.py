"""Credit ledger, reservations, credit packs, Razorpay/sandbox payments, and idempotent webhooks."""
from alembic import context, op
from alembic.script import ScriptDirectory
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _ensure_column(table_name: str, column: sa.Column) -> None:
    if context.is_offline_mode():
        op.add_column(table_name, column)
        return
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table_name):
        return
    existing = {c["name"] for c in inspector.get_columns(table_name)}
    if column.name not in existing:
        op.add_column(table_name, column)


def _ensure_table(name, *definitions):
    if context.is_offline_mode():
        return op.create_table(name, *definitions)
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(name):
        return op.create_table(name, *definitions)
    expected = sa.Table(name, sa.MetaData(), *definitions)
    actual = {column["name"]: column for column in inspector.get_columns(name)}
    if set(actual) != set(expected.columns.keys()):
        raise RuntimeError(f"Migration 0008 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    if not context.is_offline_mode():
        inspector = sa.inspect(op.get_bind())
        foundation_tables = ("subscription_plans", "user_subscriptions", "credit_balances", "usage_records")
        if any(not inspector.has_table(name) for name in foundation_tables):
            # The earlier routing release also used revision 0005. Its databases
            # skipped the product foundation when that revision was replaced.
            scripts = ScriptDirectory.from_config(context.config)
            scripts.get_revision("0005").module.upgrade()

    _ensure_column("user_subscriptions", sa.Column("gateway_subscription_id", sa.String(128), nullable=True))
    _ensure_column("user_subscriptions", sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.false()))
    _ensure_column("user_subscriptions", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    _ensure_column("credit_balances", sa.Column("reserved_credits", sa.Integer(), nullable=False, server_default="0"))

    _ensure_column("usage_records", sa.Column("estimated_provider_cost_usd", sa.Float(), nullable=False, server_default="0"))
    _ensure_column("usage_records", sa.Column("estimated_credits", sa.Integer(), nullable=False, server_default="0"))
    _ensure_column("usage_records", sa.Column("workflow_execution_id", sa.String(36), nullable=True))
    _ensure_column("usage_records", sa.Column("node_key", sa.String(64), nullable=True))
    _ensure_index("ix_usage_records_workflow_execution_id", "usage_records", ["workflow_execution_id"])

    _ensure_table(
        "credit_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("tx_type", sa.String(32), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("monthly_delta", sa.Integer(), nullable=False),
        sa.Column("purchased_delta", sa.Integer(), nullable=False),
        sa.Column("reserved_delta", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(32), nullable=False),
        sa.Column("reference_id", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_credit_tx_idempotency"),
    )
    _ensure_index("ix_credit_transactions_user_id", "credit_transactions", ["user_id"])
    _ensure_index("ix_credit_transactions_reference_id", "credit_transactions", ["reference_id"])

    _ensure_table(
        "credit_packs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("price_inr_paise", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("expiry_days", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    )

    _ensure_table(
        "payment_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("gateway", sa.String(32), nullable=False),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("reference_id", sa.String(64), nullable=False),
        sa.Column("gateway_order_id", sa.String(128), unique=True, nullable=True),
        sa.Column("gateway_payment_id", sa.String(128), nullable=True),
        sa.Column("gateway_subscription_id", sa.String(128), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_payment_records_user_id", "payment_records", ["user_id"])

    _ensure_table(
        "webhook_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("gateway", sa.String(32), nullable=False),
        sa.Column("event_id", sa.String(128), unique=True, nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    for name in ("webhook_events", "payment_records", "credit_packs", "credit_transactions"):
        op.drop_table(name)
    if context.is_offline_mode():
        op.drop_index("ix_usage_records_workflow_execution_id", table_name="usage_records")
        for col in ("node_key", "workflow_execution_id", "estimated_credits", "estimated_provider_cost_usd"):
            op.drop_column("usage_records", col)
        op.drop_column("credit_balances", "reserved_credits")
        for col in ("updated_at", "cancel_at_period_end", "gateway_subscription_id"):
            op.drop_column("user_subscriptions", col)
        return

    with op.batch_alter_table("usage_records") as batch:
        batch.drop_index("ix_usage_records_workflow_execution_id")
        batch.drop_column("node_key")
        batch.drop_column("workflow_execution_id")
        batch.drop_column("estimated_credits")
        batch.drop_column("estimated_provider_cost_usd")
    with op.batch_alter_table("credit_balances") as batch:
        batch.drop_column("reserved_credits")
    with op.batch_alter_table("user_subscriptions") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("cancel_at_period_end")
        batch.drop_column("gateway_subscription_id")

"""Durable single attempts, request identities and owned comparison jobs."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("runs", sa.Column("active_owner", sa.String(36), nullable=True))
    op.create_index("uq_runs_active_owner", "runs", ["active_owner"], unique=True)
    op.create_table("experiments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("active_owner", sa.String(36), unique=True, nullable=True),
        sa.Column("goal", sa.Text(), nullable=False), sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("lease_token", sa.String(36), nullable=True), sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_experiments_user_id", "experiments", ["user_id"])
    op.create_table("executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=True, unique=True),
        sa.Column("experiment_id", sa.String(36), sa.ForeignKey("experiments.id"), nullable=True),
        sa.Column("ordinal", sa.Integer(), nullable=False), sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("output", sa.Text(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True), sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_executions_user_id", "executions", ["user_id"])
    op.create_index("ix_executions_experiment_id", "executions", ["experiment_id"])
    op.create_table("request_keys",
        sa.Column("id", sa.String(36), primary_key=True), sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("key", sa.String(128), nullable=False), sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False),
        sa.UniqueConstraint("user_id", "key", name="uq_request_owner_key"))
    op.create_table("assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("execution_id", sa.String(36), sa.ForeignKey("executions.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False), sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("version", sa.String(32), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_assessments_execution_id", "assessments", ["execution_id"])


def downgrade():
    op.drop_index("uq_runs_active_owner", table_name="runs")
    op.drop_column("runs", "active_owner")
    for name in ("assessments", "request_keys", "executions", "experiments"):
        op.drop_table(name)

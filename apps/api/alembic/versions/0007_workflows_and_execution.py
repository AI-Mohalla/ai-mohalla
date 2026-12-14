"""Workflow definitions, versions, nodes, edges, executions, node executions, and logs."""
from alembic import context, op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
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
        raise RuntimeError(f"Migration 0007 found incompatible columns in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    _ensure_table(
        "workflows",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("current_version_id", sa.String(36), nullable=True),
        sa.Column("is_template", sa.Boolean(), nullable=False),
        sa.Column("template_slug", sa.String(64), unique=True, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_workflows_user_id", "workflows", ["user_id"])

    _ensure_table(
        "workflow_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workflow_id", sa.String(36), sa.ForeignKey("workflows.id"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("graph_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workflow_id", "version_number", name="uq_workflow_version_num"),
    )
    _ensure_index("ix_workflow_versions_workflow_id", "workflow_versions", ["workflow_id"])

    _ensure_table(
        "workflow_nodes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("workflow_versions.id"), nullable=False),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("node_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("input_mapping", sa.JSON(), nullable=False),
        sa.Column("output_mapping", sa.JSON(), nullable=False),
        sa.Column("position", sa.JSON(), nullable=False),
    )
    _ensure_index("ix_workflow_nodes_version_id", "workflow_nodes", ["version_id"])

    _ensure_table(
        "workflow_edges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("workflow_versions.id"), nullable=False),
        sa.Column("edge_key", sa.String(64), nullable=False),
        sa.Column("source_node_key", sa.String(64), nullable=False),
        sa.Column("target_node_key", sa.String(64), nullable=False),
        sa.Column("source_handle", sa.String(64), nullable=True),
        sa.Column("target_handle", sa.String(64), nullable=True),
        sa.Column("condition", sa.JSON(), nullable=True),
        sa.Column("label", sa.String(128), nullable=True),
    )
    _ensure_index("ix_workflow_edges_version_id", "workflow_edges", ["version_id"])

    _ensure_table(
        "workflow_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workflow_id", sa.String(36), sa.ForeignKey("workflows.id"), nullable=False),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("workflow_versions.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("input_payload", sa.JSON(), nullable=False),
        sa.Column("output_payload", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("paused_node_key", sa.String(64), nullable=True),
        sa.Column("checkpoint_state", sa.JSON(), nullable=True),
        sa.Column("estimated_credits", sa.Integer(), nullable=False),
        sa.Column("total_tokens_in", sa.Integer(), nullable=False),
        sa.Column("total_tokens_out", sa.Integer(), nullable=False),
        sa.Column("total_credits", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_workflow_executions_workflow_id", "workflow_executions", ["workflow_id"])
    _ensure_index("ix_workflow_executions_user_id", "workflow_executions", ["user_id"])

    _ensure_table(
        "node_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workflow_execution_id", sa.String(36), sa.ForeignKey("workflow_executions.id"), nullable=False),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("node_type", sa.String(32), nullable=False),
        sa.Column("node_name", sa.String(255), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("model_used", sa.String(255), nullable=True),
        sa.Column("provider_key", sa.String(64), nullable=True),
        sa.Column("input_data", sa.JSON(), nullable=True),
        sa.Column("output_data", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column("estimated_credits", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    _ensure_index("ix_node_executions_workflow_execution_id", "node_executions", ["workflow_execution_id"])

    _ensure_table(
        "execution_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workflow_execution_id", sa.String(36), sa.ForeignKey("workflow_executions.id"), nullable=False),
        sa.Column("node_execution_id", sa.String(36), nullable=True),
        sa.Column("node_key", sa.String(64), nullable=True),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _ensure_index("ix_execution_logs_workflow_execution_id", "execution_logs", ["workflow_execution_id"])


def downgrade():
    for name in (
        "execution_logs",
        "node_executions",
        "workflow_executions",
        "workflow_edges",
        "workflow_nodes",
        "workflow_versions",
        "workflows",
    ):
        op.drop_table(name)

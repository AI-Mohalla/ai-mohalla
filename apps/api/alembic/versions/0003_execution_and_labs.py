"""Durable single attempts, request identities and owned comparison jobs."""
from alembic import context, op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

def _ensure_table(name, *definitions):
    """Adopt matching create_all tables without discarding their records."""
    if context.is_offline_mode():
        return op.create_table(name, *definitions)
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(name):
        return op.create_table(name, *definitions)

    expected = sa.Table(name, sa.MetaData(), *definitions)
    actual = {column["name"]: column for column in inspector.get_columns(name)}
    dialect = op.get_bind().dialect
    if set(actual) != set(expected.columns.keys()):
        raise RuntimeError(f"Migration 0003 found incompatible columns in {name}.")
    for column in expected.columns:
        existing = actual[column.name]
        if (
            existing["type"].compile(dialect=dialect) != column.type.compile(dialect=dialect)
            or existing["nullable"] != column.nullable
        ):
            raise RuntimeError(f"Migration 0003 found an incompatible {name}.{column.name} column.")
    if inspector.get_pk_constraint(name)["constrained_columns"] != list(expected.primary_key.columns.keys()):
        raise RuntimeError(f"Migration 0003 found an incompatible primary key in {name}.")

    actual_foreign_keys = {
        (tuple(key["constrained_columns"]), key["referred_table"], tuple(key["referred_columns"]))
        for key in inspector.get_foreign_keys(name)
    }
    for key in expected.foreign_key_constraints:
        targets = [element.target_fullname.split(".") for element in key.elements]
        signature = (tuple(key.columns.keys()), targets[0][-2], tuple(target[-1] for target in targets))
        if signature not in actual_foreign_keys:
            raise RuntimeError(f"Migration 0003 found a missing foreign key in {name}.")
    actual_unique = {tuple(key["column_names"]) for key in inspector.get_unique_constraints(name)}
    for constraint in expected.constraints:
        if isinstance(constraint, sa.UniqueConstraint) and tuple(constraint.columns.keys()) not in actual_unique:
            raise RuntimeError(f"Migration 0003 found a missing unique constraint in {name}.")


def _ensure_index(name, table_name, columns, unique=False):
    if not context.is_offline_mode():
        indexes = {index["name"]: index for index in sa.inspect(op.get_bind()).get_indexes(table_name)}
        if name in indexes:
            index = indexes[name]
            if index["column_names"] != columns or bool(index["unique"]) != unique:
                raise RuntimeError(f"Migration 0003 found an incompatible index {name}.")
            return
    op.create_index(name, table_name, columns, unique=unique)


def upgrade():
    if context.is_offline_mode() or "active_owner" not in {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("runs")
    }:
        op.add_column("runs", sa.Column("active_owner", sa.String(36), nullable=True))
    else:
        column = next(c for c in sa.inspect(op.get_bind()).get_columns("runs") if c["name"] == "active_owner")
        if not column["nullable"] or str(column["type"]) != "VARCHAR(36)":
            raise RuntimeError("Migration 0003 found an incompatible runs.active_owner column.")
    _ensure_index("uq_runs_active_owner", "runs", ["active_owner"], unique=True)
    _ensure_table("experiments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("active_owner", sa.String(36), unique=True, nullable=True),
        sa.Column("goal", sa.Text(), nullable=False), sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("lease_token", sa.String(36), nullable=True), sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    _ensure_index("ix_experiments_user_id", "experiments", ["user_id"])
    _ensure_table("executions",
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
    _ensure_index("ix_executions_user_id", "executions", ["user_id"])
    _ensure_index("ix_executions_experiment_id", "executions", ["experiment_id"])
    _ensure_table("request_keys",
        sa.Column("id", sa.String(36), primary_key=True), sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("key", sa.String(128), nullable=False), sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id"), nullable=False),
        sa.UniqueConstraint("user_id", "key", name="uq_request_owner_key"))
    _ensure_table("assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("execution_id", sa.String(36), sa.ForeignKey("executions.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False), sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("version", sa.String(32), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    _ensure_index("ix_assessments_execution_id", "assessments", ["execution_id"])


def downgrade():
    op.drop_index("uq_runs_active_owner", table_name="runs")
    op.drop_column("runs", "active_owner")
    for name in ("assessments", "request_keys", "executions", "experiments"):
        op.drop_table(name)

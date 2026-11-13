"""Accounts, revocable sessions and ownership of new runs."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users", sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("email", sa.String(254), nullable=False, unique=True),
                    sa.Column("password_hash", sa.Text(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("auth_sessions", sa.Column("token_hash", sa.String(64), primary_key=True),
                    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    with op.batch_alter_table("runs") as batch:
        batch.add_column(sa.Column("user_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_runs_user_id", "users", ["user_id"], ["id"])
        batch.create_index("ix_runs_user_id", ["user_id"])


def downgrade():
    with op.batch_alter_table("runs") as batch:
        batch.drop_index("ix_runs_user_id")
        batch.drop_constraint("fk_runs_user_id", type_="foreignkey")
        batch.drop_column("user_id")
    op.drop_table("auth_sessions")
    op.drop_table("users")

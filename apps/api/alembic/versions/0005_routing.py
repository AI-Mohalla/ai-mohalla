"""Routing preferences, durable child attempts and shared quota counters."""
from alembic import op, context
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    # Adopt development-created tables only when their schema matches metadata.
    from app.persistence.models import RoutingSettingsRow, AttemptRow, ProviderQuotaRow
    for model in (RoutingSettingsRow, AttemptRow, ProviderQuotaRow):
        table = model.__table__
        if not context.is_offline_mode() and sa.inspect(op.get_bind()).has_table(table.name):
            inspector = sa.inspect(op.get_bind())
            actual = {c['name']: c for c in inspector.get_columns(table.name)}
            if set(actual) != set(table.columns.keys()) or any(
                actual[c.name]['nullable'] != c.nullable or actual[c.name]['type']._type_affinity != c.type._type_affinity
                for c in table.columns):
                raise RuntimeError(f"Incompatible existing routing table: {table.name}")
            unique = {tuple(c['column_names']) for c in inspector.get_unique_constraints(table.name)}
            if table.name == 'execution_attempts' and ('execution_id', 'ordinal') not in unique:
                raise RuntimeError('Missing attempt uniqueness constraint')
        else:
            table.create(op.get_bind())


def downgrade():
    op.drop_table('provider_quotas')
    op.drop_table('execution_attempts')
    op.drop_table('routing_settings')

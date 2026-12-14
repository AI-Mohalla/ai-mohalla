"""Authenticated catalog inspection, policy preview and optional service restrictions."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.api.auth import current_user, trusted_write
from app.config import settings
from app.domain.catalog import load_facts, facts_for
from app.domain.models import Preference
from app.domain.registry import build_registry_snapshot
from app.orchestration.policies import RoutingOptions, make_context, route_policy
from app.persistence.database import get_session
from app.persistence.models import RoutingSettingsRow, UserRow
from app.providers.factory import is_configured
from app.registry.catalog import capabilities_from_rows

routing_router = APIRouter(prefix='/v1/routing', dependencies=[Depends(current_user)])


def get_options(db, user_id):
    row = db.get(RoutingSettingsRow, user_id)
    return RoutingOptions.model_validate(row.options) if row else RoutingOptions(policy=settings.routing_policy)


@routing_router.get('/settings', response_model=RoutingOptions)
def read_settings(db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    return get_options(db, user.id)


@routing_router.put('/settings', response_model=RoutingOptions, dependencies=[Depends(trusted_write)])
def save_settings(body: RoutingOptions, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    known = {c.id for c in capabilities_from_rows(db)}
    if body.allowed_capabilities is not None and set(body.allowed_capabilities) - known:
        raise HTTPException(422, 'Unknown capability in allowed list.')
    row = db.get(RoutingSettingsRow, user.id)
    if row is None:
        row = RoutingSettingsRow(user_id=user.id)
        db.add(row)
    row.options = body.model_dump(mode='json')
    db.commit()
    return body


@routing_router.get('/catalog')
def catalog(db: Session = Depends(get_session)):
    facts = load_facts(settings.catalog_facts_path)
    capabilities = capabilities_from_rows(db)
    registry = build_registry_snapshot(capabilities)
    return {'revision': registry.revision, 'facts_revision': facts.revision, 'mode': settings.provider_mode,
        'items': [{'id': c.id, 'name': c.name, 'provider': c.provider_key, 'model': c.model_id,
            'available': c.available, 'configured': is_configured(c.provider_key),
            'facts': facts_for(c, facts).model_dump(mode='json'), 'stale': facts_for(c, facts).stale()} for c in capabilities]}


class Preview(BaseModel):
    goal: str = Field(min_length=1, max_length=20000)
    preference: Preference = Preference.BALANCED


@routing_router.post('/preview', dependencies=[Depends(trusted_write)])
def preview(body: Preview, db: Session = Depends(get_session), user: UserRow = Depends(current_user)):
    capabilities = capabilities_from_rows(db)
    context = make_context(body.goal, body.preference, {c.provider_key for c in capabilities if is_configured(c.provider_key)}, get_options(db, user.id), settings.provider_mode)
    return route_policy(context, build_registry_snapshot(capabilities), load_facts(settings.catalog_facts_path))

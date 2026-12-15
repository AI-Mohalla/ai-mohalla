"""Operator-managed endpoint definitions. No user-supplied URLs or stored keys."""
import os
from pathlib import Path
from urllib.parse import urlsplit
from typing import Literal
from pydantic import Field, model_validator
from app.domain.catalog import Frozen


class ProviderDefinition(Frozen):
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,64}$')
    type: Literal['openai_compatible'] = 'openai_compatible'
    base_url: str
    api_key_env: str | None = None
    enabled: bool = True
    rpm: int | None = Field(default=None, gt=0)
    rpd: int | None = Field(default=None, gt=0)

    @model_validator(mode='after')
    def endpoint(self):
        url = urlsplit(self.base_url)
        if url.scheme not in {'http', 'https'} or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError('Provider URL must be HTTP(S), without credentials/query/fragment')
        if self.id in {'mock','openai_compatible','anthropic','groq'}:
            raise ValueError('Custom provider IDs cannot override built-in adapters')
        return self

    @property
    def configured(self):
        return self.enabled and (self.api_key_env is None or bool(os.environ.get(self.api_key_env, '').strip()))


class ProviderConfiguration(Frozen):
    providers: tuple[ProviderDefinition, ...] = ()

    @model_validator(mode='after')
    def unique(self):
        if len({p.id for p in self.providers}) != len(self.providers):
            raise ValueError('Duplicate provider IDs')
        return self


def definitions():
    from app.config import settings
    if not settings.provider_config_path: return {}
    config = ProviderConfiguration.model_validate_json(Path(settings.provider_config_path).read_text())
    if settings.app_env == 'production' and any(not p.base_url.startswith('https://') for p in config.providers):
        raise ValueError('Production requires HTTPS provider URLs')
    return {p.id: p for p in config.providers}

"""Database-backed fixed-window call admission, shared by tasks and Labs."""
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.persistence.models import ProviderQuotaRow
from app.providers.base import DeliveryState, ProviderError, ProviderErrorCode
from app.providers.configuration import definitions


def reserve(db: Session, provider_key: str) -> None:
    """Reserve one minute and one day quota slot in live mode; no-op in mock mode."""
    if settings.provider_mode == "mock":
        return
    definition = definitions().get(provider_key)
    rpm = definition.rpm if definition else settings.provider_rpm
    rpd = definition.rpd if definition else settings.provider_rpd
    now = datetime.now(timezone.utc)
    # A savepoint rolls both reservations back when either quota is exhausted.
    with db.begin_nested():
        for window, limit in (
            (now.strftime("minute:%Y%m%d%H%M"), rpm),
            (now.strftime("day:%Y%m%d"), rpd),
        ):
            if limit is None:
                continue
            try:
                with db.begin_nested():
                    db.add(ProviderQuotaRow(provider_key=provider_key, window=window, calls=0))
                    db.flush()
            except IntegrityError:
                pass
            result = db.execute(
                update(ProviderQuotaRow)
                .where(
                    ProviderQuotaRow.provider_key == provider_key,
                    ProviderQuotaRow.window == window,
                    ProviderQuotaRow.calls < limit,
                )
                .values(calls=ProviderQuotaRow.calls + 1)
            )
            if result.rowcount != 1:
                raise ProviderError(
                    "Configured provider call limit reached.",
                    code=ProviderErrorCode.RATE_LIMIT,
                    delivery_state=DeliveryState.NOT_DISPATCHED,
                )

"""Centralized credit economy: calculation, atomic reservation, settlement, refunds, and ledger."""
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from math import ceil
import threading
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.models import ModelSpec
from app.persistence.models import CreditBalanceRow, CreditTransactionRow

PLATFORM_MULTIPLIER = 1.25
USD_PER_CREDIT = 0.001
_SQLITE_LOCK = threading.RLock()


def _dialect_lock(db: Session):
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "sqlite":
        return _SQLITE_LOCK
    return nullcontext()


class InsufficientCreditsError(ValueError):
    """Raised when a user's available credit balance cannot cover an operation."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def calculate_model_cost(
    model: ModelSpec,
    input_tokens: int | None,
    output_tokens: int | None,
    *,
    is_mock: bool,
    tool_credits: int = 0,
) -> tuple[float, int]:
    """Return (estimated_provider_cost_usd, credits) using model pricing and platform multiplier."""
    if is_mock:
        return 0.0, max(1, model.cost_tier) + tool_credits

    in_tok = input_tokens or 0
    out_tok = output_tokens or 0
    if in_tok == 0 and out_tok == 0:
        return 0.0, max(1, model.cost_tier) + tool_credits

    provider_usd = (in_tok / 1_000_000) * model.input_cost_per_1m_usd + (
        out_tok / 1_000_000
    ) * model.output_cost_per_1m_usd
    credits = max(1, ceil((provider_usd * PLATFORM_MULTIPLIER) / USD_PER_CREDIT)) + tool_credits
    return round(provider_usd, 6), credits


@dataclass(frozen=True)
class CreditReservation:
    idempotency_key: str
    reserved_amount: int
    from_monthly: int
    from_purchased: int


def reserve_credits(
    db: Session,
    user_id: str,
    *,
    amount: int,
    reference_type: str,
    reference_id: str,
    idempotency_key: str,
    description: str,
) -> CreditReservation:
    """Atomically reserve credits before execution, preventing negative balances and duplicate holds."""
    if amount <= 0:
        return CreditReservation(
            idempotency_key=idempotency_key,
            reserved_amount=0,
            from_monthly=0,
            from_purchased=0,
        )

    with _dialect_lock(db):
        existing = db.scalar(
            select(CreditTransactionRow).where(
                CreditTransactionRow.user_id == user_id,
                CreditTransactionRow.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            meta = existing.metadata_json or {}
            return CreditReservation(
                idempotency_key=idempotency_key,
                reserved_amount=abs(existing.amount),
                from_monthly=int(meta.get("from_monthly", 0)),
                from_purchased=int(meta.get("from_purchased", 0)),
            )

        for _ in range(4):
            balance = db.get(CreditBalanceRow, user_id)
            if balance is None:
                raise InsufficientCreditsError("No credit balance found for account.")
            db.refresh(balance)
            available = balance.monthly_remaining + balance.purchased_remaining
            if available < amount:
                raise InsufficientCreditsError(
                    f"Insufficient credits: need {amount}, have {available}."
                )

            from_monthly = min(balance.monthly_remaining, amount)
            from_purchased = amount - from_monthly

            updated = db.execute(
                update(CreditBalanceRow)
                .where(
                    CreditBalanceRow.user_id == user_id,
                    CreditBalanceRow.monthly_remaining >= from_monthly,
                    CreditBalanceRow.purchased_remaining >= from_purchased,
                )
                .values(
                    monthly_remaining=CreditBalanceRow.monthly_remaining - from_monthly,
                    purchased_remaining=CreditBalanceRow.purchased_remaining - from_purchased,
                    reserved_credits=CreditBalanceRow.reserved_credits + amount,
                    updated_at=_utcnow(),
                )
            )
            if updated.rowcount == 1:
                db.refresh(balance)
                tx = CreditTransactionRow(
                    id=str(uuid4()),
                    user_id=user_id,
                    tx_type="reserve",
                    amount=-amount,
                    monthly_delta=-from_monthly,
                    purchased_delta=-from_purchased,
                    reserved_delta=amount,
                    balance_after=balance.monthly_remaining + balance.purchased_remaining,
                    reference_type=reference_type,
                    reference_id=reference_id,
                    idempotency_key=idempotency_key,
                    description=description,
                    metadata_json={"from_monthly": from_monthly, "from_purchased": from_purchased},
                )
                db.add(tx)
                try:
                    db.commit()
                except IntegrityError:
                    db.rollback()
                    dup = db.scalar(
                        select(CreditTransactionRow).where(
                            CreditTransactionRow.user_id == user_id,
                            CreditTransactionRow.idempotency_key == idempotency_key,
                        )
                    )
                    if dup is not None:
                        meta = dup.metadata_json or {}
                        return CreditReservation(
                            idempotency_key=idempotency_key,
                            reserved_amount=abs(dup.amount),
                            from_monthly=int(meta.get("from_monthly", 0)),
                            from_purchased=int(meta.get("from_purchased", 0)),
                        )
                    raise
                return CreditReservation(
                    idempotency_key=idempotency_key,
                    reserved_amount=amount,
                    from_monthly=from_monthly,
                    from_purchased=from_purchased,
                )
            db.rollback()

    raise InsufficientCreditsError("Concurrent credit balance contention prevented reservation.")


def settle_reservation(
    db: Session,
    user_id: str,
    *,
    reservation: CreditReservation,
    actual_credits: int,
    reference_type: str,
    reference_id: str,
    idempotency_key: str,
    description: str,
) -> int:
    """Finalize actual credits used from a reservation and release any unused remainder."""
    existing = db.scalar(
        select(CreditTransactionRow).where(
            CreditTransactionRow.user_id == user_id,
            CreditTransactionRow.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return int((existing.metadata_json or {}).get("settled_credits", actual_credits))

    actual_credits = max(0, actual_credits)
    reserved = reservation.reserved_amount
    release_unused = max(0, reserved - actual_credits)
    overage = max(0, actual_credits - reserved)

    # Restore unused credits back to purchased first, then monthly.
    restore_purchased = min(reservation.from_purchased, release_unused)
    restore_monthly = release_unused - restore_purchased

    balance = db.get(CreditBalanceRow, user_id)
    if balance is None:
        return 0
    db.refresh(balance)

    extra_monthly = 0
    extra_purchased = 0
    if overage > 0:
        available = balance.monthly_remaining + balance.purchased_remaining
        billable_overage = min(overage, available)
        extra_monthly = min(balance.monthly_remaining, billable_overage)
        extra_purchased = billable_overage - extra_monthly
        settled_total = reserved + billable_overage
    else:
        settled_total = actual_credits

    release_from_reserved = min(balance.reserved_credits, reserved)
    db.execute(
        update(CreditBalanceRow)
        .where(
            CreditBalanceRow.user_id == user_id,
            CreditBalanceRow.reserved_credits >= release_from_reserved,
        )
        .values(
            monthly_remaining=CreditBalanceRow.monthly_remaining + restore_monthly - extra_monthly,
            purchased_remaining=CreditBalanceRow.purchased_remaining + restore_purchased - extra_purchased,
            reserved_credits=CreditBalanceRow.reserved_credits - release_from_reserved,
            updated_at=_utcnow(),
        )
    )
    db.refresh(balance)

    db.add(
        CreditTransactionRow(
            id=str(uuid4()),
            user_id=user_id,
            tx_type="settle",
            amount=-extra_monthly - extra_purchased + restore_monthly + restore_purchased,
            monthly_delta=restore_monthly - extra_monthly,
            purchased_delta=restore_purchased - extra_purchased,
            reserved_delta=-release_from_reserved,
            balance_after=balance.monthly_remaining + balance.purchased_remaining,
            reference_type=reference_type,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            description=description,
            metadata_json={
                "reserved": reserved,
                "settled_credits": settled_total,
                "released_unused": release_unused,
            },
        )
    )
    db.commit()
    return settled_total


def release_reservation(
    db: Session,
    user_id: str,
    *,
    reservation: CreditReservation,
    reference_type: str,
    reference_id: str,
    idempotency_key: str,
    description: str,
    tx_type: str = "refund",
) -> None:
    """Release/refund a full credit reservation when execution fails without billable cost."""
    if reservation.reserved_amount <= 0:
        return
    existing = db.scalar(
        select(CreditTransactionRow).where(
            CreditTransactionRow.user_id == user_id,
            CreditTransactionRow.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return

    balance = db.get(CreditBalanceRow, user_id)
    if balance is None:
        return
    db.refresh(balance)

    restore_total = min(balance.reserved_credits, reservation.reserved_amount)
    restore_purchased = min(reservation.from_purchased, restore_total)
    restore_monthly = restore_total - restore_purchased

    db.execute(
        update(CreditBalanceRow)
        .where(
            CreditBalanceRow.user_id == user_id,
            CreditBalanceRow.reserved_credits >= restore_total,
        )
        .values(
            monthly_remaining=CreditBalanceRow.monthly_remaining + restore_monthly,
            purchased_remaining=CreditBalanceRow.purchased_remaining + restore_purchased,
            reserved_credits=CreditBalanceRow.reserved_credits - restore_total,
            updated_at=_utcnow(),
        )
    )
    db.refresh(balance)
    db.add(
        CreditTransactionRow(
            id=str(uuid4()),
            user_id=user_id,
            tx_type=tx_type,
            amount=restore_total,
            monthly_delta=restore_monthly,
            purchased_delta=restore_purchased,
            reserved_delta=-restore_total,
            balance_after=balance.monthly_remaining + balance.purchased_remaining,
            reference_type=reference_type,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            description=description,
            metadata_json={"released": restore_total},
        )
    )
    db.commit()


def grant_credits(
    db: Session,
    user_id: str,
    *,
    monthly_delta: int = 0,
    purchased_delta: int = 0,
    set_monthly_remaining: int | None = None,
    set_monthly_allowance: int | None = None,
    tx_type: str,
    reference_type: str,
    reference_id: str,
    idempotency_key: str,
    description: str,
) -> None:
    """Idempotently grant purchased or monthly credits and record in the immutable ledger."""
    existing = db.scalar(
        select(CreditTransactionRow).where(
            CreditTransactionRow.user_id == user_id,
            CreditTransactionRow.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return

    balance = db.get(CreditBalanceRow, user_id)
    if balance is None:
        return
    db.refresh(balance)

    prev_monthly = balance.monthly_remaining
    new_monthly = (
        set_monthly_remaining
        if set_monthly_remaining is not None
        else max(0, balance.monthly_remaining + monthly_delta)
    )
    new_purchased = max(0, balance.purchased_remaining + purchased_delta)
    actual_monthly_delta = new_monthly - prev_monthly

    values: dict = {
        "monthly_remaining": new_monthly,
        "purchased_remaining": new_purchased,
        "updated_at": _utcnow(),
    }
    if set_monthly_allowance is not None:
        values["monthly_allowance"] = set_monthly_allowance
        values["last_reset_at"] = _utcnow()

    db.execute(
        update(CreditBalanceRow)
        .where(CreditBalanceRow.user_id == user_id)
        .values(**values)
    )
    db.refresh(balance)

    db.add(
        CreditTransactionRow(
            id=str(uuid4()),
            user_id=user_id,
            tx_type=tx_type,
            amount=actual_monthly_delta + purchased_delta,
            monthly_delta=actual_monthly_delta,
            purchased_delta=purchased_delta,
            reserved_delta=0,
            balance_after=balance.monthly_remaining + balance.purchased_remaining,
            reference_type=reference_type,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            description=description,
        )
    )
    db.commit()

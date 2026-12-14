"""Extensible payment gateway abstraction with Razorpay live and Sandbox implementations."""
import hashlib
import hmac
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

import httpx

from app.config import settings

SANDBOX_TEST_SECRET = "sandbox-mohalla-test-secret"


class PaymentGatewayError(RuntimeError):
    pass


@dataclass(frozen=True)
class GatewayOrder:
    gateway: str
    order_id: str
    amount: int
    currency: str
    key_id: str
    is_sandbox: bool
    sandbox_signature_preview: str | None = None


class PaymentGateway(Protocol):
    key: str

    async def create_order(self, *, amount: int, currency: str, receipt: str, notes: dict) -> GatewayOrder: ...
    def verify_payment_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool: ...
    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool: ...


def compute_hmac_sha256(secret: str, message: str | bytes) -> str:
    msg_bytes = message.encode("utf-8") if isinstance(message, str) else message
    return hmac.new(secret.encode("utf-8"), msg_bytes, hashlib.sha256).hexdigest()


class SandboxPaymentGateway:
    """Development/test payment gateway; strictly isolated from PAYMENT_MODE=live."""

    key = "sandbox"

    async def create_order(self, *, amount: int, currency: str, receipt: str, notes: dict) -> GatewayOrder:
        order_id = f"order_sandbox_{uuid4().hex[:16]}"
        return GatewayOrder(
            gateway="sandbox",
            order_id=order_id,
            amount=amount,
            currency=currency,
            key_id="rzp_test_sandbox",
            is_sandbox=True,
        )

    def sign_sandbox_payment(self, *, order_id: str, payment_id: str) -> str:
        return compute_hmac_sha256(SANDBOX_TEST_SECRET, f"{order_id}|{payment_id}")

    def verify_payment_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        if not order_id or not payment_id or not signature:
            return False
        expected = self.sign_sandbox_payment(order_id=order_id, payment_id=payment_id)
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        if not signature:
            return False
        secret = settings.razorpay_webhook_secret.strip() or SANDBOX_TEST_SECRET
        expected = compute_hmac_sha256(secret, raw_body)
        return hmac.compare_digest(expected, signature)


class RazorpayGateway:
    """Production Razorpay Orders & HMAC verification gateway."""

    key = "razorpay"

    def __init__(self) -> None:
        if not (
            settings.razorpay_key_id.strip()
            and settings.razorpay_key_secret.strip()
            and settings.razorpay_webhook_secret.strip()
        ):
            raise PaymentGatewayError("Razorpay live credentials are not configured.")
        self.key_id = settings.razorpay_key_id.strip()
        self.key_secret = settings.razorpay_key_secret.strip()
        self.webhook_secret = settings.razorpay_webhook_secret.strip()

    async def create_order(self, *, amount: int, currency: str, receipt: str, notes: dict) -> GatewayOrder:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.razorpay.com/v1/orders",
                    auth=(self.key_id, self.key_secret),
                    json={
                        "amount": amount,
                        "currency": currency,
                        "receipt": receipt[:40],
                        "notes": notes,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise PaymentGatewayError("Could not initialize Razorpay order.") from exc

        return GatewayOrder(
            gateway="razorpay",
            order_id=str(data["id"]),
            amount=int(data["amount"]),
            currency=str(data["currency"]),
            key_id=self.key_id,
            is_sandbox=False,
        )

    def verify_payment_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        if not order_id or not payment_id or not signature:
            return False
        expected = compute_hmac_sha256(self.key_secret, f"{order_id}|{payment_id}")
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        if not signature:
            return False
        expected = compute_hmac_sha256(self.webhook_secret, raw_body)
        return hmac.compare_digest(expected, signature)


def get_payment_gateway() -> PaymentGateway:
    if settings.payment_mode == "live":
        return RazorpayGateway()
    return SandboxPaymentGateway()

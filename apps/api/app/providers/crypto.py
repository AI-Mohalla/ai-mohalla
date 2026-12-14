"""Authenticated symmetric encryption at rest for user-supplied BYOK credentials."""
import base64
import hashlib
import hmac
import secrets

from app.config import settings

_DEV_FALLBACK_SALT = "mohalla-dev-byok-vault-v1"
_VERSION_PREFIX = "v1:"


def _derive_keys() -> tuple[bytes, bytes]:
    secret_material = settings.credential_encryption_key.strip() or (
        f"{_DEV_FALLBACK_SALT}:{settings.database_url}"
    )
    enc_key = hashlib.sha256(f"enc:{secret_material}".encode("utf-8")).digest()
    mac_key = hashlib.sha256(f"mac:{secret_material}".encode("utf-8")).digest()
    return enc_key, mac_key


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = bytearray()
    counter = 0
    while len(blocks) < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        blocks.extend(block)
        counter += 1
    return bytes(blocks[:length])


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a sensitive API key with a random 16-byte nonce and HMAC-SHA256 tag."""
    if not plaintext:
        return ""
    enc_key, mac_key = _derive_keys()
    nonce = secrets.token_bytes(16)
    raw = plaintext.encode("utf-8")
    stream = _keystream(enc_key, nonce, len(raw))
    cipher = bytes(a ^ b for a, b in zip(raw, stream))
    tag = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")
    return f"{_VERSION_PREFIX}{token}"


def decrypt_secret(ciphertext: str | None) -> str:
    """Verify HMAC tag and decrypt a stored BYOK API key."""
    if not ciphertext or not ciphertext.startswith(_VERSION_PREFIX):
        return ""
    try:
        blob = base64.urlsafe_b64decode(ciphertext[len(_VERSION_PREFIX) :].encode("ascii"))
        if len(blob) < 48:
            return ""
        nonce = blob[:16]
        tag = blob[16:48]
        cipher = blob[48:]
        enc_key, mac_key = _derive_keys()
        expected_tag = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected_tag):
            return ""
        stream = _keystream(enc_key, nonce, len(cipher))
        plain = bytes(a ^ b for a, b in zip(cipher, stream))
        return plain.decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return ""


def mask_api_key(api_key: str) -> str:
    cleaned = api_key.strip()
    if len(cleaned) <= 8:
        return "••••••••"
    return f"{cleaned[:4]}••••{cleaned[-4:]}"

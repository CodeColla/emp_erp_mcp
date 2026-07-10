"""
Application-level encryption for sensitive PII columns (DPDP Act safeguard).

- `EncryptedString` — SQLAlchemy TypeDecorator; AES-256-GCM, value stored as
  "enc:v1:<base64(nonce + ciphertext+tag)>" so raw DB dumps never contain
  plaintext Aadhaar/PAN/bank numbers. The "v1" tag reserves room for key
  rotation later.
- `blind_index(value)` — deterministic HMAC-SHA256 (separate key) so exact-match
  lookups stay possible on encrypted columns without decrypting the table.

Keys come from .env (PII_ENC_KEY / PII_INDEX_KEY, each base64-encoded 32 bytes):
  python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"

Writes of PII fail loudly if keys are missing — a misconfigured deployment must
never silently store plaintext.
"""

import base64
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from api.config import settings

_PREFIX = "enc:v1:"


def _load_key(b64_key: str, name: str) -> bytes:
    if not b64_key:
        raise RuntimeError(
            f"{name} is not set — PII encryption is mandatory. Generate one with: "
            "python -c \"import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())\""
        )
    key = base64.b64decode(b64_key)
    if len(key) != 32:
        raise RuntimeError(f"{name} must decode to exactly 32 bytes")
    return key


def encrypt_value(plaintext: str) -> str:
    key = _load_key(settings.pii_enc_key, "PII_ENC_KEY")
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return _PREFIX + base64.b64encode(nonce + ct).decode("ascii")


def decrypt_value(stored: str) -> str:
    if not stored.startswith(_PREFIX):
        # Value predates encryption or was written out-of-band — surface loudly.
        raise RuntimeError("Encountered non-encrypted value in an encrypted column")
    key = _load_key(settings.pii_enc_key, "PII_ENC_KEY")
    raw = base64.b64decode(stored[len(_PREFIX):])
    nonce, ct = raw[:12], raw[12:]
    return AESGCM(key).decrypt(nonce, ct, None).decode("utf-8")


def blind_index(value: str) -> str:
    """Deterministic keyed hash for exact-match lookup of encrypted values.
    Caller must normalize first (e.g. strip spaces, uppercase PAN)."""
    key = _load_key(settings.pii_index_key, "PII_INDEX_KEY")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()


class EncryptedString(TypeDecorator):
    """Transparent AES-256-GCM encryption for a text column."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return encrypt_value(str(value))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return decrypt_value(value)

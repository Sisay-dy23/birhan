"""Encryption-at-rest helpers for sensitive SME information.

Two layers:

1. Field-level encryption for sensitive profile identifiers (TIN, licence number,
   Fayda number, phone) using Fernet (AES-128-CBC + HMAC-SHA256) from the
   `cryptography` package. Values are stored with an ``enc:v1:`` prefix so that
   legacy plaintext rows remain readable and are re-encrypted when next written.
2. Whole-file encryption for uploaded SME evidence documents. Files are encrypted
   as ``BRHENC1`` + Fernet token before touching disk and decrypted only inside
   an access-checked download endpoint.

The encryption key is read from ``FIELD_ENCRYPTION_KEY`` when set; otherwise a
key is derived from the application JWT secret with a fixed label. Production
deployments should set a dedicated key (and keep it in a secret manager, outside
source control or the database).
"""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

TEXT_PREFIX = "enc:v1:"
FILE_MAGIC = b"BRHENC1"


def _derive_key(material: str) -> bytes:
    digest = hashlib.sha256(f"birhan-field-encryption:{material}".encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


@lru_cache(maxsize=4)
def _fernet(material: str) -> Fernet:
    return Fernet(_derive_key(material))


def _material() -> str:
    return settings.field_encryption_key or settings.jwt_secret


def is_encrypted_text(value: object) -> bool:
    return isinstance(value, str) and value.startswith(TEXT_PREFIX)


def encrypt_text(value: str | None) -> str | None:
    if value is None or value == "":
        return value
    if is_encrypted_text(value):
        return value
    token = _fernet(_material()).encrypt(value.encode("utf-8")).decode("ascii")
    return f"{TEXT_PREFIX}{token}"


def decrypt_text(value: str | None) -> str | None:
    if value is None or not is_encrypted_text(value):
        return value
    token = value[len(TEXT_PREFIX):]
    try:
        return _fernet(_material()).decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return "[protected: unable to decrypt with current key]"


def encrypt_bytes(data: bytes) -> bytes:
    return FILE_MAGIC + _fernet(_material()).encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    if data.startswith(FILE_MAGIC):
        try:
            return _fernet(_material()).decrypt(data[len(FILE_MAGIC):])
        except (InvalidToken, ValueError, TypeError) as exc:
            raise ValueError("Unable to decrypt stored document with the current key.") from exc
    # Legacy/unencrypted file fallback kept for backward compatibility.
    return data


def is_encrypted_bytes(data: bytes) -> bool:
    return data.startswith(FILE_MAGIC)

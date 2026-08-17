"""Fernet encryption helpers for broker secrets at rest."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings


class BrokerEncryptionError(RuntimeError):
    """Raised when BROKER_ENCRYPTION_KEY is missing or invalid."""


def _fernet() -> Fernet:
    key = (settings.broker_encryption_key or "").strip()
    if not key:
        raise BrokerEncryptionError(
            "BROKER_ENCRYPTION_KEY is not configured; cannot encrypt or decrypt "
            "broker secrets"
        )
    try:
        return Fernet(key.encode("utf-8") if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise BrokerEncryptionError(
            "BROKER_ENCRYPTION_KEY is invalid; expected a Fernet key"
        ) from exc


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a secret string; returns a Fernet token as str."""
    if not plaintext:
        raise ValueError("Cannot encrypt empty secret")
    token = _fernet().encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_secret(token: str) -> str:
    """Decrypt a Fernet token previously produced by encrypt_secret."""
    if not token:
        raise ValueError("Cannot decrypt empty token")
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise BrokerEncryptionError("Failed to decrypt broker secret") from exc

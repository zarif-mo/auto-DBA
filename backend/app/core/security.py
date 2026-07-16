from __future__ import annotations

import hashlib
from base64 import urlsafe_b64encode

from cryptography.fernet import Fernet, InvalidToken

from app.core.settings import get_settings
from app.domain.exceptions.domain_errors import ValidationError


def _derive_key(secret: str) -> bytes:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return urlsafe_b64encode(digest)


def _get_cipher() -> Fernet:
    settings = get_settings()
    return Fernet(_derive_key(settings.secret_key.get_secret_value()))


def encrypt_password(password: str) -> str:
    if not password:
        raise ValidationError(code="EMPTY_PASSWORD", message="Password cannot be empty.")
    cipher = _get_cipher()
    return cipher.encrypt(password.encode("utf-8")).decode("utf-8")


def decrypt_password(encrypted_password: str) -> str:
    cipher = _get_cipher()
    try:
        return cipher.decrypt(encrypted_password.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValidationError(
            code="INVALID_PASSWORD_TOKEN", message="Could not decrypt stored password."
        ) from exc

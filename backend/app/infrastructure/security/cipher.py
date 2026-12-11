"""Symmetric secret encryption adapter using Fernet (AES-128-CBC + HMAC-SHA256)."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.domain.exceptions import ValidationError


def _derive_fernet_key(raw_key: str) -> bytes:
    """Accept a valid Fernet key or derive a deterministic 32-byte key from a secret."""
    candidate = raw_key.strip().encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(candidate)
        if len(decoded) == 32:
            Fernet(candidate)
            return candidate
    except Exception:
        pass
    digest = hashlib.sha256(candidate).digest()
    return base64.urlsafe_b64encode(digest)


class FernetSecretCipher:
    """SecretCipherPort implementation with versioned prefix for safe migration."""

    _PREFIX = "enc:v1:"

    def __init__(self, secret_key: str) -> None:
        if not secret_key.strip():
            raise ValidationError("ENCRYPTION_KEY cannot be empty.")
        self._fernet = Fernet(_derive_fernet_key(secret_key))

    def encrypt(self, plaintext: str) -> str:
        """Encrypt plaintext and tag with version prefix."""
        if plaintext.startswith(self._PREFIX):
            return plaintext
        token = self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")
        return f"{self._PREFIX}{token}"

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt tagged ciphertext; pass through legacy untagged values."""
        if not ciphertext.startswith(self._PREFIX):
            return ciphertext
        raw_token = ciphertext[len(self._PREFIX) :].encode("utf-8")
        try:
            return self._fernet.decrypt(raw_token).decode("utf-8")
        except InvalidToken as exc:
            raise ValidationError("Unable to decrypt stored secret.") from exc

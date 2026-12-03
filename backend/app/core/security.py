from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()

# Sentinelle des comptes synthétiques : aucune vérification ne peut réussir.
DISABLED_PASSWORD_HASH = "!disabled"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    if password_hash == DISABLED_PASSWORD_HASH:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError, VerificationError, InvalidHashError:
        return False

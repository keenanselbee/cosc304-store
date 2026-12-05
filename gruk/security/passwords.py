"""Argon2id password storage, with read-only support for existing scrypt hashes."""
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.profiles import RFC_9106_LOW_MEMORY
from werkzeug.security import check_password_hash
from threading import BoundedSemaphore

# 64 MiB, three passes, four lanes; random 16-byte salt and 32-byte hash.
_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
# Web threads also serve lightweight auction polls. Bound the expensive 64-MiB
# hashes separately so a registration burst fits the existing worker budget.
_hash_slots = BoundedSemaphore(2)


def hash_password(password):
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(stored, password):
    if not isinstance(stored, str):
        return False
    if stored.startswith('$argon2'):
        try:
            with _hash_slots:
                return _hasher.verify(stored, password)
        except (InvalidHashError, VerificationError):
            return False
    # Existing passwords cannot be converted without knowing the plaintext.
    # Verify them once, then replace the hash during a successful login.
    if stored.startswith('scrypt:'):
        try:
            with _hash_slots:
                return check_password_hash(stored, password)
        except (ValueError, TypeError):
            return False
    return False


def needs_rehash(stored):
    """Call only after successful verification."""
    return not stored.startswith('$argon2id$') or _hasher.check_needs_rehash(stored)

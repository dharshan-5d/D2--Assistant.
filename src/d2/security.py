from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from d2.config import config


class LockdownManager:
    """Stores and verifies the local passphrase used to unlock D2."""

    def __init__(self) -> None:
        self.hasher = PasswordHasher()

    @staticmethod
    def validate_passphrase(passphrase: str) -> tuple[bool, str]:
        if not isinstance(passphrase, str) or len(passphrase) < 12:
            return False, "Passphrase must be at least 12 characters."
        return True, ""

    def set_passphrase(self, passphrase: str) -> tuple[bool, str]:
        valid, message = self.validate_passphrase(passphrase)
        if not valid:
            return False, message
        config.set("passphrase_hash", self.hasher.hash(passphrase))
        config.set("lockdown_unlocked", True)
        return True, "Passphrase saved."

    def verify(self, passphrase: str) -> bool:
        stored = config.get("passphrase_hash", "")
        if not stored or not isinstance(passphrase, str):
            return False
        try:
            ok = self.hasher.verify(stored, passphrase)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            ok = False
        if ok:
            config.set("lockdown_unlocked", True)
        return ok

    def enable(self) -> tuple[bool, str]:
        if not config.get("passphrase_hash", ""):
            return False, "Set a passphrase before enabling lockdown."
        config.set("lockdown_enabled", True)
        config.set("lockdown_unlocked", False)
        return True, "Lockdown enabled."

    def disable(self) -> None:
        config.set("lockdown_enabled", False)
        config.set("lockdown_unlocked", True)

    def is_locked(self) -> bool:
        return bool(config.get("lockdown_enabled", False)) and not bool(
            config.get("lockdown_unlocked", False)
        )


lockdown = LockdownManager()

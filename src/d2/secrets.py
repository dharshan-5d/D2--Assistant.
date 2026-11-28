from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import os
from pathlib import Path
from typing import Any

from d2.config import DATA_DIR

CRED_TYPE_GENERIC = 1
CRED_PERSIST_SESSION = 1
CRED_PERSIST_LOCAL_MACHINE = 2
CRED_PERSIST_ENTERPRISE = 3

DEFAULT_KEY_NAME = "D2_AI_API_KEY"


class FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", ctypes.wintypes.DWORD),
        ("dwHighDateTime", ctypes.wintypes.DWORD),
    ]


class CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", ctypes.wintypes.DWORD),
        ("Type", ctypes.wintypes.DWORD),
        ("TargetName", ctypes.wintypes.LPWSTR),
        ("Comment", ctypes.wintypes.LPWSTR),
        ("LastWritten_dwLowDateTime", ctypes.wintypes.DWORD),
        ("LastWritten_dwHighDateTime", ctypes.wintypes.DWORD),
        ("CredentialBlobSize", ctypes.wintypes.DWORD),
        ("CredentialBlob", ctypes.c_char_p),
        ("Persist", ctypes.wintypes.DWORD),
        ("AttributeCount", ctypes.wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", ctypes.wintypes.LPWSTR),
        ("UserName", ctypes.wintypes.LPWSTR),
    ]


advapi32 = getattr(ctypes.windll, "advapi32", None)
if advapi32:
    advapi32.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIALW), ctypes.wintypes.DWORD]
    advapi32.CredWriteW.restype = ctypes.wintypes.BOOL

    advapi32.CredReadW.argtypes = [
        ctypes.wintypes.LPWSTR,
        ctypes.wintypes.DWORD,
        ctypes.wintypes.DWORD,
        ctypes.POINTER(ctypes.POINTER(CREDENTIALW)),
    ]
    advapi32.CredReadW.restype = ctypes.wintypes.BOOL

    advapi32.CredDeleteW.argtypes = [ctypes.wintypes.LPWSTR, ctypes.wintypes.DWORD, ctypes.wintypes.DWORD]
    advapi32.CredDeleteW.restype = ctypes.wintypes.BOOL


class SecretsManager:
    """Manages secure credentials using Windows Credential Manager with sandbox fallback."""

    def __init__(self, fallback_dir: Path | None = None):
        self.fallback_dir = fallback_dir or (DATA_DIR / ".vault")
        self.fallback_dir.mkdir(parents=True, exist_ok=True)
        self._memory_cache: dict[str, str] = {}

    def _fallback_file(self, target: str) -> Path:
        safe_name = base64.urlsafe_b64encode(target.encode()).decode().replace("=", "")
        return self.fallback_dir / f"cred_{safe_name}.dat"

    def store_secret(self, target: str = DEFAULT_KEY_NAME, secret: str = "") -> bool:
        if not secret:
            return self.delete_secret(target)

        self._memory_cache[target] = secret
        secret_bytes = secret.encode("utf-8")

        # 1. Try Windows Credential Manager
        if advapi32:
            try:
                cred = CREDENTIALW()
                cred.Flags = 0
                cred.Type = CRED_TYPE_GENERIC
                cred.TargetName = target
                cred.CredentialBlobSize = len(secret_bytes)
                cred.CredentialBlob = secret_bytes
                cred.Persist = CRED_PERSIST_SESSION
                cred.UserName = "D2_Assistant"

                if advapi32.CredWriteW(ctypes.byref(cred), 0):
                    return True
            except Exception:
                pass

        # 2. Fallback to secure local obfuscated vault (e.g. for sandboxed test environments)
        try:
            enc = base64.b64encode(secret_bytes)
            with open(self._fallback_file(target), "wb") as f:
                f.write(enc)
            return True
        except Exception:
            return False

    def get_secret(self, target: str = DEFAULT_KEY_NAME) -> str | None:
        if target in self._memory_cache:
            return self._memory_cache[target]

        # 1. Try Windows Credential Manager
        if advapi32:
            try:
                pcred = ctypes.POINTER(CREDENTIALW)()
                if advapi32.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pcred)):
                    raw = ctypes.string_at(pcred.contents.CredentialBlob, pcred.contents.CredentialBlobSize)
                    advapi32.CredFree(pcred)
                    val = raw.decode("utf-8", errors="ignore")
                    self._memory_cache[target] = val
                    return val
            except Exception:
                pass

        # 2. Try fallback vault
        fb_file = self._fallback_file(target)
        if fb_file.exists():
            try:
                with open(fb_file, "rb") as f:
                    enc = f.read()
                val = base64.b64decode(enc).decode("utf-8", errors="ignore")
                self._memory_cache[target] = val
                return val
            except Exception:
                pass

        return None

    def has_secret(self, target: str = DEFAULT_KEY_NAME) -> bool:
        val = self.get_secret(target)
        return bool(val and val.strip())

    def delete_secret(self, target: str = DEFAULT_KEY_NAME) -> bool:
        self._memory_cache.pop(target, None)
        success = False

        if advapi32:
            try:
                if advapi32.CredDeleteW(target, CRED_TYPE_GENERIC, 0):
                    success = True
            except Exception:
                pass

        fb_file = self._fallback_file(target)
        if fb_file.exists():
            try:
                fb_file.unlink()
                success = True
            except Exception:
                pass

        return success


secrets = SecretsManager()

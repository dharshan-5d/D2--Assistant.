from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from d2.config import DEFAULT_DB_PATH

# Patterns that match potential API keys, passwords, bearer tokens, or secrets
SECRET_PATTERNS = [
    re.compile(r"gsk_[a-zA-Z0-9_-]{20,}", re.IGNORECASE),
    re.compile(r"sk-[a-zA-Z0-9_-]{20,}", re.IGNORECASE),
    re.compile(r"AIza[0-9A-Za-z-_]{35}", re.IGNORECASE),
    re.compile(r"Bearer\s+[a-zA-Z0-9_\-\.]{15,}", re.IGNORECASE),
    re.compile(r"(api[_-]?key\s*[:=]\s*)(['\"]?[a-zA-Z0-9_\-]{8,}['\"]?)", re.IGNORECASE),
    re.compile(r"(password\s*[:=]\s*)(['\"]?[^\s'\"]+['\"]?)", re.IGNORECASE),
    re.compile(r"(passphrase\s*[:=]\s*)(['\"]?[^\s'\"]+['\"]?)", re.IGNORECASE),
]


def redact_secrets(val: Any) -> Any:
    """Recursively redacts secrets and API keys from strings, dicts, or lists."""
    if isinstance(val, str):
        redacted = val
        for pat in SECRET_PATTERNS:
            if pat.groups > 0:
                redacted = pat.sub(r"\1[REDACTED]", redacted)
            else:
                redacted = pat.sub("[REDACTED]", redacted)
        return redacted
    elif isinstance(val, dict):
        new_dict = {}
        for k, v in val.items():
            k_lower = str(k).lower()
            if any(s in k_lower for s in ("key", "secret", "password", "token", "passphrase", "auth")):
                new_dict[k] = "[REDACTED]"
            else:
                new_dict[k] = redact_secrets(v)
        return new_dict
    elif isinstance(val, list):
        return [redact_secrets(item) for item in val]
    return val


class AuditLogger:
    """SQLite-backed audit log ensuring no secrets or API keys are ever stored or printed."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    heard_text TEXT,
                    layer_matched TEXT,
                    tool TEXT NOT NULL,
                    arguments TEXT,
                    status TEXT NOT NULL,
                    result TEXT,
                    error TEXT
                )
                """
            )
            conn.commit()

    def log(
        self,
        tool: str,
        status: str,  # "success", "blocked", "denied", "failed", "pending_confirmation"
        heard_text: str | None = None,
        layer_matched: str | None = None,
        arguments: dict[str, Any] | None = None,
        result: Any | None = None,
        error: str | None = None,
    ) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        clean_text = redact_secrets(heard_text) if heard_text else None
        clean_args = redact_secrets(arguments) if arguments else {}
        clean_result = redact_secrets(result) if result else None
        clean_error = redact_secrets(error) if error else None

        args_json = json.dumps(clean_args)
        result_json = json.dumps(clean_result) if clean_result is not None else None

        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO audit_logs (
                    timestamp, heard_text, layer_matched, tool, arguments, status, result, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now_iso,
                    clean_text,
                    layer_matched,
                    tool,
                    args_json,
                    status,
                    result_json,
                    clean_error,
                ),
            )
            conn.commit()
            return cursor.lastrowid or 0

    def get_recent_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, timestamp, heard_text, layer_matched, tool, arguments, status, result, error
                FROM audit_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cursor.fetchall()
            logs = []
            for r in rows:
                logs.append(
                    {
                        "id": r["id"],
                        "timestamp": r["timestamp"],
                        "heard_text": r["heard_text"],
                        "layer_matched": r["layer_matched"],
                        "tool": r["tool"],
                        "arguments": json.loads(r["arguments"]) if r["arguments"] else {},
                        "status": r["status"],
                        "result": json.loads(r["result"]) if r["result"] else None,
                        "error": r["error"],
                    }
                )
            return logs

    def clear(self) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM audit_logs")
            conn.commit()


audit = AuditLogger()

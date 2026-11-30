from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = ROOT_DIR / "logs"

DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = DATA_DIR / "d2_runtime.db"


class ConfigManager:
    """Manages application settings and SQLite persistence."""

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
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            # Default values from D2 Spec
            defaults = {
                "online_mode": "false",
                "theme": "dark",
                "font_size": "medium",
                "language": "en",
                "user_title": "sir",
                "butler_replies": "true",
                "emergency_stop_key": "Escape",
                "max_task_steps": "15",
                "lockdown_enabled": "false",
                "lockdown_unlocked": "true",
                "passphrase_hash": "",
                "first_run_complete": "false",
            }
            for k, v in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, v),
                )
            conn.commit()

    def get(self, key: str, default: Any = None) -> Any:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            if row is None:
                return default
            val = row["value"]
            if val.lower() == "true":
                return True
            if val.lower() == "false":
                return False
            try:
                return json.loads(val)
            except (json.JSONDecodeError, TypeError):
                return val

    def set(self, key: str, value: Any) -> None:
        if isinstance(value, bool):
            str_val = "true" if value else "false"
        elif isinstance(value, (dict, list)):
            str_val = json.dumps(value)
        else:
            str_val = str(value)

        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str_val),
            )
            conn.commit()

    def is_online(self) -> bool:
        return bool(self.get("online_mode", False))

    def set_online(self, enabled: bool) -> None:
        self.set("online_mode", enabled)


config = ConfigManager()

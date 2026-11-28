from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from d2.config import CONFIG_DIR


class BlocklistManager:
    """Evaluates whether processes, window titles, URLs, or filesystem paths are blocked."""

    def __init__(self, blocklist_path: Path | str | None = None):
        self.blocklist_path = Path(blocklist_path) if blocklist_path else CONFIG_DIR / "blocklist.json"
        self.processes: set[str] = set()
        self.window_title_keywords: list[str] = []
        self.domains: set[str] = set()
        self.folders: list[str] = []
        self.reload()

    def reload(self) -> None:
        if not self.blocklist_path.exists():
            return
        try:
            with open(self.blocklist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.processes = {p.lower() for p in data.get("processes", [])}
            self.window_title_keywords = [w.lower() for w in data.get("window_title_keywords", [])]
            self.domains = {d.lower() for d in data.get("domains", [])}
            self.folders = [f.replace("/", "\\").lower() for f in data.get("folders", [])]
        except Exception as e:
            # Fallback to safe defaults if file read fails
            print(f"[Warning] Failed to load blocklist: {e}")

    def is_process_blocked(self, process_name: str) -> tuple[bool, str]:
        if not process_name:
            return False, ""
        clean_name = process_name.strip().lower()
        if not clean_name.endswith(".exe"):
            clean_name_exe = f"{clean_name}.exe"
        else:
            clean_name_exe = clean_name

        if clean_name in self.processes or clean_name_exe in self.processes:
            return True, f"Process '{process_name}' is blocked by security policy."
        return False, ""

    def is_window_title_blocked(self, title: str) -> tuple[bool, str]:
        if not title:
            return False, ""
        title_lower = title.lower()
        for kw in self.window_title_keywords:
            if kw in title_lower:
                return True, f"Window title containing '{kw}' is blocked by security policy."
        return False, ""

    def is_domain_blocked(self, url_or_domain: str) -> tuple[bool, str]:
        if not url_or_domain:
            return False, ""
        clean = url_or_domain.strip().lower()
        if "://" in clean:
            parsed = urlparse(clean)
            domain = parsed.hostname or clean
        else:
            domain = clean.split("/")[0]

        for blocked in self.domains:
            if domain == blocked or domain.endswith(f".{blocked}"):
                return True, f"Domain '{domain}' is blocked by security policy."
        return False, ""

    def is_folder_blocked(self, path_str: str) -> tuple[bool, str]:
        if not path_str:
            return False, ""
        norm_path = str(Path(path_str).resolve()).lower() if Path(path_str).is_absolute() else path_str.replace("/", "\\").lower()
        for blocked_folder in self.folders:
            if blocked_folder in norm_path:
                return True, f"Folder path matching '{blocked_folder}' is blocked by security policy."
        return False, ""

    def get_all(self) -> dict[str, list[str]]:
        return {
            "processes": sorted(list(self.processes)),
            "window_title_keywords": sorted(self.window_title_keywords),
            "domains": sorted(list(self.domains)),
            "folders": sorted(self.folders),
        }

    def add_item(self, category: str, item: str) -> bool:
        clean = item.strip().lower()
        if not clean:
            return False

        if category == "processes":
            self.processes.add(clean)
        elif category == "window_title_keywords":
            if clean not in self.window_title_keywords:
                self.window_title_keywords.append(clean)
        elif category == "domains":
            self.domains.add(clean)
        elif category == "folders":
            if clean not in self.folders:
                self.folders.append(clean)
        else:
            return False

        self._save()
        return True

    def remove_item(self, category: str, item: str) -> bool:
        clean = item.strip().lower()
        removed = False

        if category == "processes" and clean in self.processes:
            self.processes.remove(clean)
            removed = True
        elif category == "window_title_keywords" and clean in self.window_title_keywords:
            self.window_title_keywords.remove(clean)
            removed = True
        elif category == "domains" and clean in self.domains:
            self.domains.remove(clean)
            removed = True
        elif category == "folders" and clean in self.folders:
            self.folders.remove(clean)
            removed = True

        if removed:
            self._save()
        return removed

    def _save(self) -> None:
        try:
            data = self.get_all()
            with open(self.blocklist_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[Warning] Failed to save blocklist: {e}")

    def check_arguments(self, args: dict[str, Any]) -> tuple[bool, str]:
        """Scans arbitrary tool arguments for any blocked process, path, url, or keyword."""
        for key, value in args.items():
            if not isinstance(value, str):
                continue
            key_lower = key.lower()

            if any(k in key_lower for k in ("process", "app", "exe", "binary")):
                blocked, reason = self.is_process_blocked(value)
                if blocked:
                    return True, reason

            if any(k in key_lower for k in ("url", "site", "domain", "link")):
                blocked, reason = self.is_domain_blocked(value)
                if blocked:
                    return True, reason

            if any(k in key_lower for k in ("path", "folder", "file", "dir")):
                blocked, reason = self.is_folder_blocked(value)
                if blocked:
                    return True, reason

            if "title" in key_lower:
                blocked, reason = self.is_window_title_blocked(value)
                if blocked:
                    return True, reason

            # Also check if any format command or malicious instruction is attempted
            if "format" in value.lower() and (":" in value or "c:" in value.lower()):
                return True, "Disk format commands are strictly blocked."

            if key_lower in ("path", "drive", "target") and any(d in value.lower() for d in ("c:", "d:")):
                if "format" in str(args).lower():
                    return True, "Disk format commands are strictly blocked."

        return False, ""


blocklist = BlocklistManager()

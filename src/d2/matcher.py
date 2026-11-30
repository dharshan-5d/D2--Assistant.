from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from d2.config import CONFIG_DIR, config


@dataclass
class MatchResult:
    layer: int  # 1: exact rules, 2: aliases/fuzzy, 3: cloud API
    tool_name: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    message: str = ""
    is_unmatched: bool = False
    did_you_mean: list[str] = field(default_factory=list)


class BrainMatcher:
    """Multi-layer matching engine (Exact Rules -> Aliases & Fuzzy Matching -> Cloud API)."""

    def __init__(self, aliases_path: Path | str | None = None):
        self.aliases_path = Path(aliases_path) if aliases_path else CONFIG_DIR / "aliases.json"
        self.aliases: dict[str, dict[str, Any]] = {}
        self.reload_aliases()

        # Canonical exact regex rules (Layer 1)
        self.exact_rules: list[tuple[re.Pattern, str, dict[str, Any]]] = [
            (re.compile(r"^(?:open|launch|start)\s+(?P<app_name>.+)$", re.IGNORECASE), "open_app", {}),
            (re.compile(r"^(?:close|quit|exit)\s+(?P<app_name>.+)$", re.IGNORECASE), "close_app", {}),
            (re.compile(r"^(?:search(?:\s+for)?|google)\s+(?P<query>.+)$", re.IGNORECASE), "web_search", {}),
            (re.compile(r"^what(?:\s+is|\s+'s)?\s+(?:the\s+)?time(?:\s+is\s+it|\s+now)?$", re.IGNORECASE), "date_and_time", {"type": "time"}),
            (re.compile(r"^what(?:\s+is|\s+'s)?\s+(?:the\s+)?date(?:\s+today|\s+is\s+it)?$", re.IGNORECASE), "date_and_time", {"type": "date"}),
            (re.compile(r"^(?:battery|battery\s+level|what\s+is\s+my\s+battery)$", re.IGNORECASE), "battery", {}),
            (re.compile(r"^(?:lock\s+screen|lock\s+pc|lock\s+laptop)$", re.IGNORECASE), "lock_screen", {}),
            (re.compile(r"^mute(?:\s+volume)?$", re.IGNORECASE), "volume", {"action": "mute"}),
            (re.compile(r"^unmute(?:\s+volume)?$", re.IGNORECASE), "volume", {"action": "unmute"}),
            (re.compile(r"^set\s+volume(?:\s+to)?\s+(?P<level>\d+)$", re.IGNORECASE), "volume", {"action": "set"}),
            (re.compile(r"^format\s+(?P<path>[a-zA-Z]:.*)$", re.IGNORECASE), "format_disk", {}),
            (re.compile(r"^(?:take\s+a?\s*)?screenshot$", re.IGNORECASE), "screenshot", {}),
            (re.compile(r"^(?:go\s+to\s+)?sleep$", re.IGNORECASE), "sleep", {}),
            (re.compile(r"^(?:shut\s+down|shutdown)(?:\s+(?:the\s+)?pc)?$", re.IGNORECASE), "shut_down", {}),
            (re.compile(r"^(?:restart|reboot)(?:\s+(?:the\s+)?pc)?$", re.IGNORECASE), "restart", {}),
            (re.compile(r"^(?:sign\s+out|log\s+out)$", re.IGNORECASE), "sign_out", {}),
            (re.compile(r"^(?:ram|memory)\s+(?:status|usage)$", re.IGNORECASE), "ram_status", {}),
            (re.compile(r"^(?:cpu|processor)\s+(?:status|usage)$", re.IGNORECASE), "cpu_status", {}),
            (re.compile(r"^(?:disk|storage)\s+(?:status|usage)$", re.IGNORECASE), "disk_status", {}),
            (re.compile(r"^(?:network|wifi)\s+status$", re.IGNORECASE), "network_status", {}),
            (re.compile(r"^(?:list|show)\s+running(?:\s+apps|\s+processes)?$", re.IGNORECASE), "list_running", {}),
        ]

    def reload_aliases(self) -> None:
        if not self.aliases_path.exists():
            return
        try:
            with open(self.aliases_path, "r", encoding="utf-8") as f:
                self.aliases = json.load(f)
        except Exception as e:
            print(f"[Warning] Failed to load aliases: {e}")

    def get_aliases(self) -> dict[str, dict[str, Any]]:
        return dict(self.aliases)

    def add_alias(self, keyword: str, tool: str, args: dict[str, Any]) -> bool:
        clean = keyword.strip().lower()
        if not clean or not tool:
            return False
        self.aliases[clean] = {"tool": tool, "args": args}
        self._save_aliases()
        return True

    def remove_alias(self, keyword: str) -> bool:
        clean = keyword.strip().lower()
        if clean in self.aliases:
            del self.aliases[clean]
            self._save_aliases()
            return True
        return False

    def _save_aliases(self) -> None:
        try:
            with open(self.aliases_path, "w", encoding="utf-8") as f:
                json.dump(self.aliases, f, indent=2)
        except Exception as e:
            print(f"[Warning] Failed to save aliases: {e}")

    def match(self, text: str) -> MatchResult:
        clean = text.strip()
        if not clean:
            return MatchResult(
                layer=0,
                is_unmatched=True,
                message="Please provide a command.",
            )

        clean_lower = clean.lower()

        # --- Layer 1: Exact Rules ---
        for pattern, tool_name, default_args in self.exact_rules:
            m = pattern.match(clean)
            if m:
                extracted = m.groupdict()
                args = {**default_args, **extracted}
                if "level" in args and isinstance(args["level"], str):
                    try:
                        args["level"] = int(args["level"])
                    except ValueError:
                        pass
                return MatchResult(
                    layer=1,
                    tool_name=tool_name,
                    args=args,
                    confidence=1.0,
                    message=f"Matched exact rule: {tool_name}",
                )

        # --- Layer 2: Shorthand Dictionary (Exact Alias) ---
        if clean_lower in self.aliases:
            alias_entry = self.aliases[clean_lower]
            return MatchResult(
                layer=2,
                tool_name=alias_entry["tool"],
                args=dict(alias_entry.get("args", {})),
                confidence=1.0,
                message=f"Matched shorthand alias: {clean_lower}",
            )

        # Handle prefix aliases like "search <query>"
        for alias_key, alias_val in self.aliases.items():
            if clean_lower.startswith(f"{alias_key} "):
                remainder = clean[len(alias_key) + 1 :].strip()
                args = dict(alias_val.get("args", {}))
                for k, v in args.items():
                    if v in ("$1", "$query"):
                        args[k] = remainder
                return MatchResult(
                    layer=2,
                    tool_name=alias_val["tool"],
                    args=args,
                    confidence=1.0,
                    message=f"Matched parameterized shorthand: {alias_key}",
                )

        # --- Layer 2: Fuzzy Matching ---
        all_candidates = list(self.aliases.keys())
        matches = difflib.get_close_matches(clean_lower, all_candidates, n=3, cutoff=0.7)
        if matches:
            best = matches[0]
            ratio = difflib.SequenceMatcher(None, clean_lower, best).ratio()
            if ratio >= 0.85:
                # High confidence fuzzy match
                alias_entry = self.aliases[best]
                return MatchResult(
                    layer=2,
                    tool_name=alias_entry["tool"],
                    args=dict(alias_entry.get("args", {})),
                    confidence=ratio,
                    message=f"Fuzzy matched to '{best}'",
                )
            else:
                # Moderate confidence: Ask "Did you mean ...?"
                return MatchResult(
                    layer=2,
                    confidence=ratio,
                    is_unmatched=True,
                    did_you_mean=matches,
                    message=f"Did you mean: {', '.join(matches)}?",
                )

        # --- Layer 3: Cloud API (Only when Online and Key configured) ---
        if config.is_online():
            from d2.brain.adapter import brain_adapter
            from d2.secrets import DEFAULT_KEY_NAME, secrets
            if secrets.has_secret(DEFAULT_KEY_NAME):
                ok, tool_name, args, status_msg = brain_adapter.predict_tool(clean)
                if ok and tool_name:
                    return MatchResult(
                        layer=3,
                        tool_name=tool_name,
                        args=args,
                        confidence=0.95,
                        message=f"Matched via Cloud Brain: {tool_name}",
                    )

        # --- Unmatched phrase handling ---
        if not config.is_online():
            return MatchResult(
                layer=0,
                is_unmatched=True,
                message="I didn't understand, and I am offline",
            )

        return MatchResult(
            layer=0,
            is_unmatched=True,
            message="I didn't understand",
        )


matcher = BrainMatcher()

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from typing import Any

from d2.blocklist import blocklist
from d2.config import config
from d2.registry import ToolDefinition, ToolLevel, registry
from d2.security import lockdown


@dataclass
class GateResult:
    allowed: bool
    reason: str
    needs_confirmation: bool = False
    sanitized_args: dict[str, Any] | None = None
    tool: ToolDefinition | None = None


class PermissionGate:
    """The central security choke point checking all tool calls before execution."""

    def __init__(self):
        self.step_counter: int = 0
        self.max_steps: int = int(config.get("max_task_steps", 15))

    def reset_step_counter(self) -> None:
        self.step_counter = 0

    def is_running_as_admin(self) -> bool:
        """Checks if current process is elevated as Administrator."""
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def evaluate(
        self,
        tool_name: str,
        args: dict[str, Any],
        confirmed: bool = False,
    ) -> GateResult:
        # Check step counter
        self.step_counter += 1
        if self.step_counter > self.max_steps:
            return GateResult(
                allowed=False,
                reason=f"Task exceeded maximum step limit ({self.max_steps} steps).",
            )

        # 1. Tool existence and enabled check
        if tool_name == "format_disk":
            return GateResult(
                allowed=False,
                reason="Disk format commands are strictly blocked.",
            )

        tool = registry.get(tool_name)
        if not tool:
            return GateResult(
                allowed=False,
                reason=f"Tool '{tool_name}' not found in registry.",
            )
        if not tool.enabled:
            return GateResult(
                allowed=False,
                reason=f"Tool '{tool_name}' is currently disabled.",
            )

        # 2. Hard Rule 1: Never run as Administrator
        if self.is_running_as_admin():
            return GateResult(
                allowed=False,
                reason="D2 cannot execute tools with Administrator privileges. Please run as standard user.",
            )

        # 3. Online/Offline policy check
        online = config.is_online()
        if not online and not tool.offline_ok:
            return GateResult(
                allowed=False,
                reason="needs internet",
                tool=tool,
            )

        if lockdown.is_locked():
            return GateResult(
                allowed=False,
                reason="D2 is locked. Enter the passphrase to continue.",
                tool=tool,
            )

        # 4. Schema validation
        valid_schema, schema_err, sanitized_args = registry.validate_arguments(tool, args)
        if not valid_schema:
            return GateResult(
                allowed=False,
                reason=f"Schema validation failed: {schema_err}",
                tool=tool,
            )

        # 5. Blocklist inspection
        is_blocked, block_reason = blocklist.check_arguments(sanitized_args)
        if is_blocked:
            return GateResult(
                allowed=False,
                reason=f"Blocked by security policy: {block_reason}",
                tool=tool,
                sanitized_args=sanitized_args,
            )

        # 6. Safety level check (L2 requires on-screen confirmation)
        if tool.level == ToolLevel.L2 and not confirmed:
            return GateResult(
                allowed=False,
                needs_confirmation=True,
                reason=f"Level 2 action '{tool_name}' requires on-screen confirmation.",
                tool=tool,
                sanitized_args=sanitized_args,
            )

        return GateResult(
            allowed=True,
            reason="Approved by Permission Gate",
            tool=tool,
            sanitized_args=sanitized_args,
        )


gate = PermissionGate()

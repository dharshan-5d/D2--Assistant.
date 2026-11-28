from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path
from typing import Any

# Ensure src is in sys.path
SRC_DIR = Path(__file__).resolve().parent.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import d2.tools  # Register tools
from d2.audit import audit
from d2.config import ROOT_DIR, config
from d2.gate import gate
from d2.matcher import matcher
from d2.registry import ToolLevel, registry


class D2BridgeApi:
    """Python to JavaScript communication bridge for pywebview."""

    def __init__(self):
        self.pending_confirmations: dict[str, dict[str, Any]] = {}
        self.is_stopped: bool = False

    def get_status(self) -> dict[str, Any]:
        return {
            "online": config.is_online(),
            "theme": config.get("theme", "dark"),
            "user_title": config.get("user_title", "sir"),
            "version": "0.1.0",
        }

    def toggle_online(self, enabled: bool) -> dict[str, Any]:
        config.set_online(bool(enabled))
        audit.log(
            tool="system:toggle_online",
            status="success",
            heard_text=f"Online toggled to {enabled}",
            arguments={"online_mode": enabled},
        )
        return {"online": config.is_online()}

    def submit_command(self, text: str) -> dict[str, Any]:
        self.is_stopped = False
        text_clean = text.strip()
        if not text_clean:
            return {"is_unmatched": True, "message": "Please enter a command."}

        # Match via Brain layers
        match = matcher.match(text_clean)
        if match.is_unmatched or not match.tool_name:
            audit.log(
                tool="unmatched",
                status="blocked",
                heard_text=text_clean,
                layer_matched=f"Layer {match.layer}",
                result=match.message,
            )
            return {
                "is_unmatched": True,
                "message": match.message,
                "did_you_mean": match.did_you_mean,
            }

        # Evaluate through Permission Gate
        eval_result = gate.evaluate(match.tool_name, match.args, confirmed=False)

        # Handle L2 confirmation requirement
        if eval_result.needs_confirmation:
            action_id = str(uuid.uuid4())
            self.pending_confirmations[action_id] = {
                "tool": match.tool_name,
                "args": eval_result.sanitized_args or match.args,
                "text": text_clean,
                "layer": match.layer,
            }
            audit.log(
                tool=match.tool_name,
                status="pending_confirmation",
                heard_text=text_clean,
                layer_matched=f"Layer {match.layer}",
                arguments=eval_result.sanitized_args or match.args,
            )
            return {
                "needs_confirmation": True,
                "action_id": action_id,
                "tool": match.tool_name,
                "args": eval_result.sanitized_args or match.args,
                "reason": eval_result.reason,
            }

        if not eval_result.allowed:
            audit.log(
                tool=match.tool_name,
                status="blocked",
                heard_text=text_clean,
                layer_matched=f"Layer {match.layer}",
                arguments=eval_result.sanitized_args or match.args,
                error=eval_result.reason,
            )
            return {
                "allowed": False,
                "tool": match.tool_name,
                "reason": eval_result.reason,
                "args": eval_result.sanitized_args or match.args,
            }

        # Allowed tool execution
        tool = eval_result.tool
        sanitized = eval_result.sanitized_args or {}
        try:
            exec_res = tool.handler(**sanitized) if tool else None
            audit.log(
                tool=match.tool_name,
                status="success",
                heard_text=text_clean,
                layer_matched=f"Layer {match.layer}",
                arguments=sanitized,
                result=exec_res,
            )
            return {
                "allowed": True,
                "tool": match.tool_name,
                "args": sanitized,
                "message": f"Executed {match.tool_name} successfully",
                "result": exec_res,
            }
        except Exception as e:
            audit.log(
                tool=match.tool_name,
                status="failed",
                heard_text=text_clean,
                layer_matched=f"Layer {match.layer}",
                arguments=sanitized,
                error=str(e),
            )
            return {
                "allowed": False,
                "tool": match.tool_name,
                "reason": f"Execution error: {e}",
                "args": sanitized,
            }

    def confirm_action(self, action_id: str, approved: bool) -> dict[str, Any]:
        action_data = self.pending_confirmations.pop(action_id, None)
        if not action_data:
            return {"status": "error", "message": "Action expired or not found."}

        tool_name = action_data["tool"]
        args = action_data["args"]
        text = action_data["text"]
        layer = action_data["layer"]

        if not approved:
            audit.log(
                tool=tool_name,
                status="denied",
                heard_text=text,
                layer_matched=f"Layer {layer}",
                arguments=args,
                result="Action denied by user or timed out.",
            )
            return {
                "status": "denied",
                "tool": tool_name,
                "args": args,
                "message": "Action was denied.",
            }

        # Gate re-evaluation with confirmed=True
        eval_result = gate.evaluate(tool_name, args, confirmed=True)
        if not eval_result.allowed:
            audit.log(
                tool=tool_name,
                status="blocked",
                heard_text=text,
                layer_matched=f"Layer {layer}",
                arguments=args,
                error=eval_result.reason,
            )
            return {
                "status": "blocked",
                "tool": tool_name,
                "args": args,
                "message": eval_result.reason,
            }

        tool = eval_result.tool
        sanitized = eval_result.sanitized_args or args
        try:
            exec_res = tool.handler(**sanitized) if tool else None
            audit.log(
                tool=tool_name,
                status="success",
                heard_text=text,
                layer_matched=f"Layer {layer}",
                arguments=sanitized,
                result=exec_res,
            )
            return {
                "status": "success",
                "tool": tool_name,
                "args": sanitized,
                "message": f"Confirmed action '{tool_name}' executed successfully.",
                "result": exec_res,
            }
        except Exception as e:
            audit.log(
                tool=tool_name,
                status="failed",
                heard_text=text,
                layer_matched=f"Layer {layer}",
                arguments=sanitized,
                error=str(e),
            )
            return {
                "status": "error",
                "tool": tool_name,
                "args": sanitized,
                "message": f"Execution error: {e}",
            }

    def emergency_stop(self) -> dict[str, Any]:
        self.is_stopped = True
        self.pending_confirmations.clear()
        gate.reset_step_counter()
        audit.log(
            tool="emergency_stop",
            status="denied",
            heard_text="Emergency stop triggered",
            result="All pending actions halted and queues cleared.",
        )
        return {"status": "stopped", "message": "Emergency stop executed."}

    def get_audit_logs(self) -> list[dict[str, Any]]:
        return audit.get_recent_logs(limit=40)

    def get_tools(self) -> list[dict[str, Any]]:
        tool_list = []
        for t in registry.list_all():
            tool_list.append(
                {
                    "name": t.name,
                    "level": t.level.value,
                    "offline_ok": t.offline_ok,
                    "description": t.description,
                    "category": t.category,
                    "enabled": t.enabled,
                }
            )
        return tool_list


def create_app():
    import webview

    api = D2BridgeApi()
    ui_path = Path(__file__).resolve().parent / "ui" / "index.html"

    window = webview.create_window(
        title="D2",
        url=str(ui_path),
        width=1040,
        height=740,
        min_size=(800, 600),
        background_color="#080f18",
        js_api=api,
    )
    return window, api


if __name__ == "__main__":
    import webview
    window, api = create_app()
    webview.start(gui="edgechromium", debug=False)

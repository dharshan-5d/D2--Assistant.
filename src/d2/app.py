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
from d2.blocklist import blocklist
from d2.brain.adapter import PROVIDER_PRESETS, brain_adapter
from d2.config import ROOT_DIR, config
from d2.gate import gate
from d2.matcher import matcher
from d2.registry import ToolLevel, registry
from d2.secrets import DEFAULT_KEY_NAME, secrets
from d2.security import lockdown
from d2.voice.stt import stt_engine
from d2.voice.tts import voice_engine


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

    def get_setup_state(self) -> dict[str, Any]:
        return {"complete": bool(config.get("first_run_complete", False)),
                "online": config.is_online(),
                "has_passphrase": bool(config.get("passphrase_hash", ""))}

    def complete_setup(self, user_title: str, online: bool, passphrase: str = "") -> dict[str, Any]:
        if passphrase:
            ok, message = lockdown.set_passphrase(passphrase)
            if not ok:
                return {"ok": False, "message": message}
        config.set("user_title", user_title.strip() or "sir")
        config.set_online(bool(online))
        config.set("first_run_complete", True)
        return {"ok": True, "state": self.get_setup_state()}

    def toggle_online(self, enabled: bool) -> dict[str, Any]:
        config.set_online(bool(enabled))
        audit.log(
            tool="system:toggle_online",
            status="success",
            heard_text=f"Online toggled to {enabled}",
            arguments={"online_mode": enabled},
        )
        return {"online": config.is_online()}

    def get_brain_settings(self) -> dict[str, Any]:
        has_key = secrets.has_secret(DEFAULT_KEY_NAME)
        return {
            "provider": brain_adapter.get_provider(),
            "base_url": brain_adapter.get_base_url(),
            "model": brain_adapter.get_model_name(),
            "has_key": has_key,
            "masked_key": "••••••••••••••••" if has_key else "",
            "requests_count": brain_adapter.get_requests_count(),
            "presets": PROVIDER_PRESETS,
        }

    def save_brain_settings(
        self,
        provider: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
    ) -> dict[str, Any]:
        config.set("brain_provider", provider.strip().lower())
        config.set("brain_base_url", base_url.strip())
        config.set("brain_model", model.strip())

        if api_key and api_key.strip() and not api_key.startswith("••"):
            secrets.store_secret(DEFAULT_KEY_NAME, api_key.strip())

        audit.log(
            tool="settings:save_brain",
            status="success",
            heard_text="Updated cloud brain provider settings",
            arguments={"provider": provider, "model": model, "base_url": base_url},
        )
        return self.get_brain_settings()

    def remove_api_key(self) -> dict[str, Any]:
        secrets.delete_secret(DEFAULT_KEY_NAME)
        audit.log(
            tool="settings:remove_api_key",
            status="success",
            heard_text="Removed cloud API key from Windows Credential Manager",
        )
        return {"status": "success", "has_key": False}

    def test_brain_connection(self) -> dict[str, Any]:
        res = brain_adapter.test_connection()
        audit.log(
            tool="settings:test_connection",
            status="success" if res.get("ok") else "failed",
            result=res,
        )
        return res

    def get_blocklist(self) -> dict[str, list[str]]:
        return blocklist.get_all()

    def update_blocklist(self, category: str, item: str, action: str) -> dict[str, Any]:
        if action == "add":
            ok = blocklist.add_item(category, item)
        elif action == "remove":
            ok = blocklist.remove_item(category, item)
        else:
            ok = False

        audit.log(
            tool="settings:update_blocklist",
            status="success" if ok else "failed",
            arguments={"category": category, "item": item, "action": action},
        )
        return {"ok": ok, "blocklist": blocklist.get_all()}

    def toggle_tool(self, tool_name: str, enabled: bool) -> dict[str, Any]:
        ok = registry.set_tool_enabled(tool_name, enabled)
        audit.log(
            tool="settings:toggle_tool",
            status="success" if ok else "failed",
            arguments={"tool": tool_name, "enabled": enabled},
        )
        return {"ok": ok, "tool": tool_name, "enabled": enabled}

    def get_aliases(self) -> dict[str, dict[str, Any]]:
        return matcher.get_aliases()

    def update_alias(
        self, keyword: str, tool: str, args: dict[str, Any], action: str
    ) -> dict[str, Any]:
        if action == "add":
            ok = matcher.add_alias(keyword, tool, args)
        elif action == "remove":
            ok = matcher.remove_alias(keyword)
        else:
            ok = False

        audit.log(
            tool="settings:update_alias",
            status="success" if ok else "failed",
            arguments={"keyword": keyword, "tool": tool, "action": action},
        )
        return {"ok": ok, "aliases": matcher.get_aliases()}

    def save_assistant_settings(self, user_title: str, butler_replies: bool) -> dict[str, Any]:
        config.set("user_title", user_title.strip())
        config.set("butler_replies", bool(butler_replies))
        return {
            "user_title": config.get("user_title"),
            "butler_replies": config.get("butler_replies"),
        }

    def get_voice_settings(self) -> dict[str, Any]:
        return {
            "selected_voice": voice_engine.get_selected_voice(),
            "speed": voice_engine.get_voice_speed(),
            "volume": voice_engine.get_voice_volume(),
            "pitch": voice_engine.get_voice_pitch(),
            "installed_voices": voice_engine.list_installed_windows_voices(),
            "custom_voices": voice_engine.list_custom_piper_voices(),
            "command_hints": stt_engine.get_command_hints(),
        }

    def save_passphrase(self, passphrase: str) -> dict[str, Any]:
        ok, message = lockdown.set_passphrase(passphrase)
        return {"ok": ok, "message": message}

    def set_lockdown(self, enabled: bool) -> dict[str, Any]:
        if enabled:
            ok, message = lockdown.enable()
        else:
            lockdown.disable()
            ok, message = True, "Lockdown disabled."
        return {"ok": ok, "message": message, "locked": lockdown.is_locked()}

    def unlock(self, passphrase: str) -> dict[str, Any]:
        ok = lockdown.verify(passphrase)
        return {"ok": ok, "message": "Unlocked." if ok else "Incorrect passphrase.", "locked": lockdown.is_locked()}

    def save_voice_settings(
        self,
        voice_name: str,
        speed: float,
        pitch: float,
        volume: int,
    ) -> dict[str, Any]:
        config.set("voice_name", voice_name.strip())
        config.set("voice_speed", float(speed))
        config.set("voice_pitch", float(pitch))
        config.set("voice_volume", int(volume))
        audit.log(
            tool="settings:save_voice",
            status="success",
            heard_text="Updated voice synthesis preferences",
            arguments={"voice": voice_name, "speed": speed, "volume": volume},
        )
        return self.get_voice_settings()

    def test_voice(self, phrase: str | None = None) -> dict[str, Any]:
        ok = voice_engine.preview_voice(phrase)
        return {"ok": ok, "phrase": phrase or "Good evening, sir. D2 is at your service."}

    def import_voice_file(self, onnx_path: str, json_path: str | None = None) -> dict[str, Any]:
        ok = voice_engine.import_piper_voice(onnx_path, json_path)
        return {"ok": ok, "custom_voices": voice_engine.list_custom_piper_voices()}

    def delete_voice_file(self, voice_name: str) -> dict[str, Any]:
        ok = voice_engine.delete_custom_voice(voice_name)
        return {"ok": ok, "custom_voices": voice_engine.list_custom_piper_voices()}

    def speak_phrase(self, text: str) -> dict[str, Any]:
        ok = voice_engine.speak(text)
        return {"ok": ok}

    def get_command_hints(self) -> list[str]:
        return stt_engine.get_command_hints()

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

    def get_capability_report(self) -> list[dict[str, Any]]:
        """Returns a truthful registry-level capability table without executing actions."""
        admin = gate.is_running_as_admin()
        report = []
        for tool in registry.list_all():
            if admin:
                status = "needs Admin (D2 refuses to run elevated)"
            elif tool.handler.__name__ == "dummy_handler":
                status = "not possible (placeholder handler)"
            else:
                status = "works (registered; action not invoked)"
            report.append({
                "name": tool.name,
                "level": tool.level.value,
                "offline_ok": tool.offline_ok,
                "status": status,
            })
        return report


def create_app():
    import webview
    from d2.tray import TrayController

    api = D2BridgeApi()
    resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    ui_candidates = (
        resource_root / "ui" / "index.html",
        resource_root / "d2" / "ui" / "index.html",
        Path(__file__).resolve().parent / "ui" / "index.html",
    )
    ui_path = next((candidate for candidate in ui_candidates if candidate.exists()), None)
    if ui_path is None:
        raise FileNotFoundError("D2 UI asset not found in the application bundle")

    window = webview.create_window(
        title="D2",
        url=str(ui_path),
        width=1040,
        height=740,
        min_size=(800, 600),
        background_color="#080f18",
        js_api=api,
    )
    tray = TrayController(window, api)
    tray.start()
    return window, api


if __name__ == "__main__":
    import webview
    window, api = create_app()
    webview.start(gui="edgechromium", debug=False)

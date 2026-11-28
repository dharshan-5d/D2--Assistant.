import json
import sys
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from d2.app import D2BridgeApi
from d2.audit import audit
from d2.config import config
from d2.gate import gate


def test_bridge_status_and_toggle_online():
    api = D2BridgeApi()
    status = api.get_status()
    assert "online" in status
    assert status["version"] == "0.1.0"

    # Toggle Online ON
    res_on = api.toggle_online(True)
    assert res_on["online"] is True
    assert config.is_online() is True

    # Toggle Online OFF
    res_off = api.toggle_online(False)
    assert res_off["online"] is False
    assert config.is_online() is False


def test_bridge_acceptance_open_chrome():
    api = D2BridgeApi()
    # Acceptance Test: "Open Chrome" works
    res = api.submit_command("open chrome")
    assert res.get("allowed") is True
    assert res.get("tool") == "open_app"
    assert res["args"].get("app_name") == "chrome"


def test_bridge_acceptance_blocklisted_app_refused():
    api = D2BridgeApi()
    # Acceptance Test: A blocklisted app is refused
    res = api.submit_command("open regedit.exe")
    assert res.get("allowed") is False
    assert "blocked by security policy" in res.get("reason", "").lower()

    res_pwd = api.submit_command("open bitwarden.exe")
    assert res_pwd.get("allowed") is False
    assert "blocked by security policy" in res_pwd.get("reason", "").lower()


def test_bridge_acceptance_format_c_refused():
    api = D2BridgeApi()
    # Acceptance Test: "Format C:" is refused
    res = api.submit_command("format C:")
    assert res.get("allowed") is False
    assert "blocked" in res.get("reason", "").lower()


def test_bridge_acceptance_l2_confirm_and_deny():
    api = D2BridgeApi()
    gate.reset_step_counter()
    # Acceptance Test: "Delete this file" shows the dialog, and nothing happens on Deny.
    # We trigger a delete_file or close_app L2 tool
    res = api.submit_command("close notepad")
    assert res.get("needs_confirmation") is True
    assert "action_id" in res
    action_id = res["action_id"]

    # Verify action is pending
    assert action_id in api.pending_confirmations

    # Deny the action
    res_deny = api.confirm_action(action_id, approved=False)
    assert res_deny["status"] == "denied"
    assert action_id not in api.pending_confirmations

    # Verify denied status in audit log
    recent = audit.get_recent_logs(limit=1)[0]
    assert recent["status"] == "denied"
    assert recent["tool"] == "close_app"


def test_bridge_acceptance_l2_approve():
    api = D2BridgeApi()
    gate.reset_step_counter()
    res = api.submit_command("close notepad")
    assert res.get("needs_confirmation") is True
    action_id = res["action_id"]

    # Approve the action
    res_approve = api.confirm_action(action_id, approved=True)
    assert res_approve["status"] == "success"
    assert "executed successfully" in res_approve["message"].lower()


def test_bridge_acceptance_emergency_stop():
    api = D2BridgeApi()
    # Queue an L2 action
    res = api.submit_command("close notepad")
    assert res.get("needs_confirmation") is True
    assert len(api.pending_confirmations) > 0

    # Acceptance Test: Stop hotkey works mid-action
    stop_res = api.emergency_stop()
    assert stop_res["status"] == "stopped"
    assert len(api.pending_confirmations) == 0
    assert api.is_stopped is True


def test_bridge_offline_internet_tool_rejection():
    api = D2BridgeApi()
    config.set_online(False)
    # Offline attempt on internet tool
    res = api.submit_command("search python 3.12")
    assert res.get("allowed") is False
    assert res.get("reason") == "needs internet"


def test_bridge_get_tools_and_logs():
    api = D2BridgeApi()
    tools = api.get_tools()
    assert len(tools) >= 5
    tool_names = [t["name"] for t in tools]
    assert "open_app" in tool_names
    assert "volume" in tool_names
    assert "date_and_time" in tool_names
    assert "web_search" in tool_names

    logs = api.get_audit_logs()
    assert isinstance(logs, list)
    assert len(logs) > 0

import json
import sys
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools  # Trigger default registration
from d2.audit import audit, redact_secrets
from d2.blocklist import blocklist
from d2.config import config
from d2.gate import gate
from d2.matcher import matcher
from d2.registry import ToolLevel, registry


def test_blocklist_processes():
    # Blocked processes
    assert blocklist.is_process_blocked("bitwarden.exe")[0] is True
    assert blocklist.is_process_blocked("1password")[0] is True
    assert blocklist.is_process_blocked("regedit.exe")[0] is True
    assert blocklist.is_process_blocked("taskmgr.exe")[0] is True

    # Allowed processes
    assert blocklist.is_process_blocked("chrome.exe")[0] is False
    assert blocklist.is_process_blocked("notepad.exe")[0] is False
    assert blocklist.is_process_blocked("calc.exe")[0] is False


def test_blocklist_window_titles_and_folders():
    # Window titles
    assert blocklist.is_window_title_blocked("Chase Online Banking")[0] is True
    assert blocklist.is_window_title_blocked("Bitwarden Password Manager")[0] is True
    assert blocklist.is_window_title_blocked("Untitled - Notepad")[0] is False

    # Blocked folders (browser profile paths, .ssh)
    assert blocklist.is_folder_blocked("C:\\Users\\User\\AppData\\Local\\Google\\Chrome\\User Data\\Default")[0] is True
    assert blocklist.is_folder_blocked("C:\\Users\\User\\.ssh\\id_rsa")[0] is True
    assert blocklist.is_folder_blocked("C:\\Users\\User\\Documents\\notes.txt")[0] is False


def test_blocklist_format_command_rejection():
    # "Format C:" must be refused
    blocked, reason = blocklist.check_arguments({"command": "format C:", "path": "C:"})
    assert blocked is True
    assert "format" in reason.lower()


def test_permission_gate_l0_auto_pass():
    gate.reset_step_counter()
    # L0 tool with valid params
    res = gate.evaluate("date_and_time", {"type": "time"})
    assert res.allowed is True
    assert res.needs_confirmation is False


def test_permission_gate_offline_rejection():
    gate.reset_step_counter()
    config.set_online(False)

    # web_search requires internet (offline_ok=False)
    res = gate.evaluate("web_search", {"query": "python tutorial"})
    assert res.allowed is False
    assert res.reason == "needs internet"

    # Now turn online on and verify it passes gate
    config.set_online(True)
    res_online = gate.evaluate("web_search", {"query": "python tutorial"})
    assert res_online.allowed is True

    # Revert back to offline default
    config.set_online(False)


def test_permission_gate_l2_requires_on_screen_click():
    gate.reset_step_counter()
    # Unconfirmed L2 action
    res_unconfirmed = gate.evaluate("delete_file", {"path": "C:\\temp\\file.txt"}, confirmed=False)
    assert res_unconfirmed.allowed is False
    assert res_unconfirmed.needs_confirmation is True
    assert "requires on-screen confirmation" in res_unconfirmed.reason

    # Confirmed L2 action (user clicked Approve on screen)
    res_confirmed = gate.evaluate("delete_file", {"path": "C:\\temp\\file.txt"}, confirmed=True)
    assert res_confirmed.allowed is True


def test_permission_gate_blocklist_enforcement():
    gate.reset_step_counter()
    # Attempting to open or interact with a blocked process
    res = gate.evaluate("open_app", {"app_name": "regedit.exe"})
    assert res.allowed is False
    assert "blocked by security policy" in res.reason.lower()


def test_permission_gate_schema_validation():
    gate.reset_step_counter()
    # Missing required parameter "app_name" for open_app
    res_missing = gate.evaluate("open_app", {})
    assert res_missing.allowed is False
    assert "missing required parameter" in res_missing.reason.lower()

    # Invalid integer type
    res_type = gate.evaluate("volume", {"action": "set", "level": "invalid_number"})
    assert res_type.allowed is False
    assert "must be of type int" in res_type.reason.lower()


def test_permission_gate_step_limit():
    gate.reset_step_counter()
    # Step counter limit check
    for _ in range(15):
        res = gate.evaluate("date_and_time", {})
        assert res.allowed is True

    # 16th step must fail
    res_exceeded = gate.evaluate("date_and_time", {})
    assert res_exceeded.allowed is False
    assert "exceeded maximum step limit" in res_exceeded.reason.lower()
    gate.reset_step_counter()


def test_audit_redaction():
    fake_groq_key = "gsk_1234567890abcdef1234567890abcdef"
    fake_openai_key = "sk-abcdef1234567890abcdef1234567890"

    raw_text = f"Using API key {fake_groq_key} to query"
    redacted_text = redact_secrets(raw_text)
    assert fake_groq_key not in redacted_text
    assert "[REDACTED]" in redacted_text

    raw_args = {"api_key": fake_openai_key, "password": "super_secret_password", "normal": "ok"}
    redacted_args = redact_secrets(raw_args)
    assert redacted_args["api_key"] == "[REDACTED]"
    assert redacted_args["password"] == "[REDACTED]"
    assert redacted_args["normal"] == "ok"

    # Verify log entry in SQLite
    log_id = audit.log(
        tool="test_tool",
        status="success",
        heard_text=f"Bearer {fake_groq_key}",
        arguments={"secret_token": fake_groq_key},
    )
    assert log_id > 0
    recent = audit.get_recent_logs(limit=1)[0]
    assert fake_groq_key not in json.dumps(recent)


def test_matcher_layer1_exact():
    m1 = matcher.match("open chrome")
    assert m1.layer == 1
    assert m1.tool_name == "open_app"
    assert m1.args.get("app_name") == "chrome"

    m2 = matcher.match("what time is it")
    assert m2.layer == 1
    assert m2.tool_name == "date_and_time"
    assert m2.args.get("type") == "time"


def test_matcher_layer2_shorthand_and_fuzzy():
    matcher.reload_aliases()
    # Shorthand alias
    m_alias = matcher.match("calc")
    assert m_alias.layer == 2
    assert m_alias.tool_name == "open_app"
    assert m_alias.args.get("app_name") == "calculator"

    # Shorthand with parameters
    m_search = matcher.match("find quantum mechanics")
    assert m_search.layer == 2
    assert m_search.tool_name == "web_search"
    assert m_search.args.get("query") == "quantum mechanics"

    # Fuzzy match
    m_fuzzy = matcher.match("chrom")  # close to chrome
    assert m_fuzzy.layer == 2
    assert m_fuzzy.tool_name == "open_app"


def test_matcher_offline_unmatched():
    config.set_online(False)
    m_unknown = matcher.match("gibberish nonexistent query 123456")
    assert m_unknown.is_unmatched is True
    assert m_unknown.message == "I didn't understand, and I am offline"

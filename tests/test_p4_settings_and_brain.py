import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools  # Register default tools
from d2.app import D2BridgeApi
from d2.audit import audit
from d2.brain.adapter import BrainAdapter, brain_adapter
from d2.config import config
from d2.gate import gate
from d2.matcher import matcher
from d2.registry import registry
from d2.secrets import DEFAULT_KEY_NAME, SecretsManager, secrets


def test_secrets_manager_storage(tmp_path):
    sm = SecretsManager(fallback_dir=tmp_path)
    test_key = "gsk_test_api_key_1234567890abcdef"
    target = "D2_UNIT_TEST_KEY"

    assert sm.has_secret(target) is False
    assert sm.store_secret(target, test_key) is True
    assert sm.has_secret(target) is True
    assert sm.get_secret(target) == test_key
    assert sm.delete_secret(target) is True
    assert sm.has_secret(target) is False


def test_brain_adapter_hard_rule_2_enforcement():
    adapter = BrainAdapter()

    # 1. Valid JSON tool call
    valid_json = '{"tool": "open_app", "args": {"app_name": "chrome"}}'
    ok, tool, args, msg = adapter._parse_and_validate_ai_output(valid_json)
    assert ok is True
    assert tool == "open_app"
    assert args == {"app_name": "chrome"}

    # 2. Markdown fenced code block (should be cleanly unpacked or rejected if code)
    fenced_json = '```json\n{"tool": "volume", "args": {"action": "mute"}}\n```'
    ok2, tool2, args2, msg2 = adapter._parse_and_validate_ai_output(fenced_json)
    assert ok2 is True
    assert tool2 == "volume"

    # 3. Arbitrary Python code (MUST BE REJECTED)
    arbitrary_code = 'import os\nos.system("calc.exe")'
    ok_code, _, _, _ = adapter._parse_and_validate_ai_output(arbitrary_code)
    assert ok_code is False

    # 4. Conversational free text (MUST BE REJECTED)
    free_text = "I have opened Chrome for you, sir!"
    ok_text, _, _, _ = adapter._parse_and_validate_ai_output(free_text)
    assert ok_text is False

    # 5. Unknown hallucinated tool (MUST BE REJECTED)
    hallucinated = '{"tool": "hack_the_planet", "args": {}}'
    ok_hallucinated, _, _, _ = adapter._parse_and_validate_ai_output(hallucinated)
    assert ok_hallucinated is False


def test_brain_adapter_timeout_and_fallback():
    adapter = BrainAdapter()
    adapter.timeout_seconds = 0.05
    adapter.max_retries = 0
    config.set_online(True)
    secrets.store_secret(DEFAULT_KEY_NAME, "gsk_fake_key_test")

    # Mock timeout on HTTP request
    with patch("urllib.request.urlopen", side_effect=TimeoutError("Connection timed out")):
        ok, tool, args, err = adapter.predict_tool("some complicated query")
        assert ok is False
        assert "Cloud brain unavailable" in err

    config.set_online(False)


def test_brain_layer_3_in_matcher():
    config.set_online(True)
    secrets.store_secret(DEFAULT_KEY_NAME, "gsk_valid_key")

    mock_resp = '{"tool": "date_and_time", "args": {"type": "time"}}'
    mock_http = MagicMock()
    mock_http.status = 200
    mock_http.read.return_value = json.dumps({"choices": [{"message": {"content": mock_resp}}]}).encode("utf-8")
    mock_http.__enter__.return_value = mock_http

    with patch("urllib.request.urlopen", return_value=mock_http):
        res = matcher.match("could you kindly tell me the exact current hour")
        assert res.layer == 3
        assert res.tool_name == "date_and_time"
        assert res.args.get("type") == "time"

    config.set_online(False)


def test_live_blocklist_editor():
    api = D2BridgeApi()
    gate.reset_step_counter()
    test_app = "malicious_game.exe"

    # Initially allowed
    assert api.submit_command(f"open {test_app}").get("allowed") is True

    # Add to blocklist via bridge
    res_add = api.update_blocklist("processes", test_app, "add")
    assert res_add["ok"] is True
    assert test_app in res_add["blocklist"]["processes"]

    # Now must be refused by Permission Gate
    res_blocked = api.submit_command(f"open {test_app}")
    assert res_blocked.get("allowed") is False
    assert "blocked by security policy" in res_blocked.get("reason", "").lower()

    # Remove from blocklist
    res_rem = api.update_blocklist("processes", test_app, "remove")
    assert res_rem["ok"] is True
    assert test_app not in res_rem["blocklist"]["processes"]

    # Allowed again
    assert api.submit_command(f"open {test_app}").get("allowed") is True


def test_live_tool_toggle():
    api = D2BridgeApi()
    gate.reset_step_counter()

    # Disable date_and_time
    api.toggle_tool("date_and_time", False)
    assert registry.get("date_and_time").enabled is False

    # Gate must refuse it
    eval_res = gate.evaluate("date_and_time", {"type": "all"})
    assert eval_res.allowed is False
    assert "is currently disabled" in eval_res.reason

    # Re-enable date_and_time
    api.toggle_tool("date_and_time", True)
    assert registry.get("date_and_time").enabled is True
    eval_res_on = gate.evaluate("date_and_time", {"type": "all"})
    assert eval_res_on.allowed is True


def test_live_shorthand_dictionary():
    api = D2BridgeApi()
    kw = "xyztest"

    # Add alias
    res_add = api.update_alias(kw, "open_app", {"app_name": "calc"}, "add")
    assert res_add["ok"] is True
    assert kw in res_add["aliases"]

    # Match shorthand
    m = matcher.match(kw)
    assert m.layer == 2
    assert m.tool_name == "open_app"

    # Remove alias
    res_rem = api.update_alias(kw, "", {}, "remove")
    assert res_rem["ok"] is True
    assert kw not in res_rem["aliases"]


def test_save_brain_settings_redaction():
    api = D2BridgeApi()
    fake_key = "gsk_1234567890abcdef1234567890abcdef"

    api.save_brain_settings("groq", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", fake_key)
    settings = api.get_brain_settings()
    assert settings["has_key"] is True
    assert settings["masked_key"] == "••••••••••••••••"
    assert fake_key not in json.dumps(settings)

    # Check audit log
    recent = audit.get_recent_logs(limit=1)[0]
    assert fake_key not in json.dumps(recent)

    # Remove key cleanup
    del_res = api.remove_api_key()
    assert del_res["has_key"] is False

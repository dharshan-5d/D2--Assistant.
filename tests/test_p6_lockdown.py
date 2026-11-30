import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools
from d2.config import config
from d2.gate import gate
from d2.matcher import matcher
from d2.security import lockdown


def test_passphrase_requires_12_characters():
    ok, message = lockdown.set_passphrase("too-short")
    assert ok is False
    assert "12" in message


def test_lockdown_blocks_until_correct_passphrase():
    old_enabled = config.get("lockdown_enabled", False)
    old_unlocked = config.get("lockdown_unlocked", True)
    old_hash = config.get("passphrase_hash", "")
    try:
        assert lockdown.set_passphrase("correct horse battery")[0] is True
        assert lockdown.enable()[0] is True
        gate.reset_step_counter()
        locked = gate.evaluate("date_and_time", {})
        assert locked.allowed is False
        assert "locked" in locked.reason.lower()
        assert lockdown.verify("wrong passphrase") is False
        assert lockdown.verify("correct horse battery") is True
        assert gate.evaluate("date_and_time", {}).allowed is True
    finally:
        config.set("lockdown_enabled", old_enabled)
        config.set("lockdown_unlocked", old_unlocked)
        config.set("passphrase_hash", old_hash)
        gate.reset_step_counter()


def test_power_commands_are_l2_and_never_execute_without_click():
    for command, tool in (
        ("sleep", "sleep"),
        ("shut down", "shut_down"),
        ("restart", "restart"),
        ("sign out", "sign_out"),
    ):
        match = matcher.match(command)
        assert match.tool_name == tool
        result = gate.evaluate(tool, match.args, confirmed=False)
        assert result.needs_confirmation is True
        assert result.allowed is False

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from d2.app import D2BridgeApi
from d2.config import config


def test_setup_rejects_short_passphrase_and_persists_choice():
    api = D2BridgeApi()
    old_complete = config.get("first_run_complete", False)
    old_online = config.is_online()
    old_title = config.get("user_title", "sir")
    try:
        rejected = api.complete_setup("sir", False, "short")
        assert rejected["ok"] is False
        accepted = api.complete_setup("operator", False, "a sufficiently long passphrase")
        assert accepted["ok"] is True
        assert accepted["state"]["complete"] is True
        assert accepted["state"]["online"] is False
    finally:
        config.set("first_run_complete", old_complete)
        config.set_online(old_online)
        config.set("user_title", old_title)

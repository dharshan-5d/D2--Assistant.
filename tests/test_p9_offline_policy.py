import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools
from d2.app import D2BridgeApi
from d2.config import config


def test_offline_web_command_never_opens_browser(monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url))
    old_online = config.is_online()
    try:
        config.set_online(False)
        result = D2BridgeApi().submit_command("search private notes")
        assert result["allowed"] is False
        assert result["reason"] == "needs internet"
        assert opened == []
    finally:
        config.set_online(old_online)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from d2.app import D2BridgeApi
from d2.tray import TrayController


def test_tray_controller_is_safe_noop_outside_windows():
    tray = TrayController(object(), D2BridgeApi())
    if sys.platform != "win32":
        assert tray.start() is False

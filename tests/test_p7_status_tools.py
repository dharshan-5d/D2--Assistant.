import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools
from d2.app import D2BridgeApi
from d2.registry import registry
from d2.tools.handlers import handle_system_status


def test_status_tools_are_registered_and_offline_ok():
    for name in ("ram_status", "cpu_status", "disk_status", "network_status", "list_running", "open_settings"):
        tool = registry.get(name)
        assert tool is not None
        assert tool.offline_ok is True


def test_cpu_status_is_local_only():
    result = handle_system_status("cpu")
    assert result["status"] == "success"
    assert result["logical_processors"] >= 1


def test_capability_report_marks_placeholders_truthfully():
    report = D2BridgeApi().get_capability_report()
    by_name = {entry["name"]: entry for entry in report}
    assert by_name["cpu_status"]["status"].startswith("works")
    assert by_name["battery"]["status"].startswith("works")
    assert by_name["lock_screen"]["status"].startswith("works")

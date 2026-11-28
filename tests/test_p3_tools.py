import sys
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from d2.tools.handlers import (
    handle_date_and_time,
    handle_open_app,
    handle_screenshot,
    handle_volume,
    handle_web_search,
)


def test_tool_date_and_time():
    res = handle_date_and_time(type="all")
    assert res["status"] == "success"
    assert "time" in res
    assert "date" in res
    assert "sir" in res["message"]

    res_time = handle_date_and_time(type="time")
    assert res_time["status"] == "success"
    assert "The time is" in res_time["message"]


def test_tool_volume():
    # Test mute
    res_mute = handle_volume(action="mute")
    assert res_mute["status"] == "success"

    # Test up
    res_up = handle_volume(action="up", step=4)
    assert res_up["status"] == "success"

    # Test set
    res_set = handle_volume(action="set", level=50)
    assert res_set["status"] == "success"


def test_tool_open_app():
    # Test safe resolution (mock subprocess to avoid opening windows during test)
    res = handle_open_app("notepad")
    assert res["status"] == "success"
    assert res["target"] == "notepad.exe"


def test_tool_web_search():
    res = handle_web_search("python 3.12 documentation")
    assert res["status"] == "success"
    assert "q=python+3.12+documentation" in res["url"]


def test_tool_screenshot(tmp_path):
    res = handle_screenshot(target_folder=str(tmp_path))
    assert res["status"] == "success"
    assert Path(res["path"]).exists()
    assert Path(res["path"]).stat().st_size > 0

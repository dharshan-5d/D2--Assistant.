import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from d2.app import SRC_DIR


def test_source_ui_asset_exists():
    assert (SRC_DIR / "d2" / "ui" / "index.html").exists()

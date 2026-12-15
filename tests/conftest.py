import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bpd import config  # noqa: E402


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    """Point every path at a temp folder so tests never touch real project data."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "WAREHOUSE_DIR", tmp_path / "wh")
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "wh" / "test.sqlite")
    monkeypatch.setattr(config, "INSIGHTS_DIR", tmp_path / "insights")
    return tmp_path

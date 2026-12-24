import pytest

from agents.budget import Pace
from tools import cache, result


@pytest.fixture(autouse=True)
def safe_test_settings(monkeypatch, tmp_path):
    """Every test gets its own empty cache and memory, and does not sleep between retries."""
    monkeypatch.setattr(result, "WAIT_SECONDS", 0)
    monkeypatch.setattr("agents.runner.PAUSE_SECONDS", 0)
    monkeypatch.setattr("evaluation.patience.WAIT_SECONDS", 0)
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr("api.memory.PATH", tmp_path / "memory.sqlite3")  # never the real one


@pytest.fixture(autouse=True)
def fresh_pace(monkeypatch):
    """Each test starts with no sent requests, so many tests together never have to wait."""
    monkeypatch.setattr("agents.budget.PACE", Pace())

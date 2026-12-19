import pytest

from tools import cache, result


@pytest.fixture(autouse=True)
def safe_test_settings(monkeypatch, tmp_path):
    """Every test gets its own empty cache and does not sleep between retries."""
    monkeypatch.setattr(result, "WAIT_SECONDS", 0)
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path / "cache")

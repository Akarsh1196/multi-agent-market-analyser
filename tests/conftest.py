import pytest

from tools import result


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    """Tests should not sleep between retries."""
    monkeypatch.setattr(result, "WAIT_SECONDS", 0)

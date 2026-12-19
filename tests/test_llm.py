import pytest

from agents import llm


@pytest.fixture(autouse=True)
def no_real_settings(monkeypatch, tmp_path):
    """Never read the real .env file in tests."""
    monkeypatch.setattr(llm, "ENV_FILE", tmp_path / ".env")
    for name in ["GEMINI_API_KEY", "GOOGLE_API_KEY", "LLM_MODEL"]:
        monkeypatch.delenv(name, raising=False)


def test_missing_key_gives_a_clear_error():
    with pytest.raises(llm.MissingKey, match="GEMINI_API_KEY"):
        llm.get_llm()


def test_model_can_be_changed_with_one_setting(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    assert llm.get_llm().model == "gemini-3.1-flash-lite"
    monkeypatch.setenv("LLM_MODEL", "gemini/gemini-3.6-flash")
    assert llm.get_llm().model == "gemini-3.6-flash"

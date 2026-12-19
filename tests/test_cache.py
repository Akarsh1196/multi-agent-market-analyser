from tools import cache
from tools.cache import cached_fetch


def counter():
    """A fake download that returns 1, then 2, then 3..."""
    calls = []

    def download():
        calls.append(1)
        return len(calls)

    return download


def test_second_call_uses_the_cache_and_keeps_the_original_time():
    download = counter()
    first = cached_fetch("prices", 60, "Fake", download)
    second = cached_fetch("prices", 60, "Fake", download)
    assert first == second and second["data"] == 1


def test_old_answer_is_fetched_again():
    download = counter()
    cached_fetch("prices", 0, "Fake", download)
    assert cached_fetch("prices", 0, "Fake", download)["data"] == 2


def test_errors_are_not_saved():
    def broken():
        raise ConnectionError()

    assert cached_fetch("prices", 60, "Fake", broken)["ok"] is False
    assert cached_fetch("prices", 60, "Fake", counter())["ok"] is True


def test_damaged_file_is_ignored():
    cached_fetch("prices", 60, "Fake", counter())
    (cache.CACHE_DIR / "prices.json").write_text("{half")
    assert cached_fetch("prices", 60, "Fake", lambda: "new")["data"] == "new"


def test_key_cannot_escape_the_cache_folder():
    cached_fetch("../../evil", 60, "Fake", counter())
    assert [file.parent for file in cache.CACHE_DIR.rglob("*.json")] == [cache.CACHE_DIR]


def test_works_without_a_writable_disk(monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path / "file" / "folder")
    assert cached_fetch("prices", 60, "Fake", counter())["ok"] is True

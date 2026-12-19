from scripts.phase0_check import parse_headlines


def test_parse_headlines_cleans_text_and_skips_empty_titles():
    # Fake news items, so the test needs no internet and always gives the same result.
    items = [
        {"content": {"title": "<b>TCS</b> &lt;script&gt;wins\u200b deal\n", "pubDate": "2026-01-02T03:04:05Z"}},
        {"content": {"title": None}},
        {"content": None},
        {"content": {"title": "Second story"}},
        {"content": {"title": "Third story"}},
    ]

    assert parse_headlines(items, limit=2) == [
        {"date": "2026-01-02", "title": "TCS wins deal"},
        {"date": "unknown", "title": "Second story"},
    ]

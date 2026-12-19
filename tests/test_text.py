import pytest

from tools.text import clean_text, wrap_untrusted


@pytest.mark.parametrize(
    "dirty, clean",
    [
        ("<b>TCS</b> wins deal", "TCS wins deal"),
        ("&lt;script&gt;bad&lt;/script&gt; news", "bad news"),
        ("hidden\u200b\x00 text\n", "hidden text"),
        ("P/E < 10 and yield > 5", "P/E < 10 and yield > 5"),
        (None, ""),
    ],
)
def test_clean_text(dirty, clean):
    assert clean_text(dirty) == clean


def test_long_text_is_cut():
    assert len(clean_text("a" * 500)) == 200


def test_untrusted_text_gets_a_new_marker_every_time():
    first, second = wrap_untrusted("news"), wrap_untrusted("news")
    marker = first.splitlines()[1]
    assert first.splitlines()[1:] == [marker, "news", marker]
    assert marker not in second

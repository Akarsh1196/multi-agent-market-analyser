import pytest

from tools.text import clean_text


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

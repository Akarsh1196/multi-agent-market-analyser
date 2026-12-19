"""Clean untrusted text from the internet before it reaches a prompt or the UI."""

import html
import re
import unicodedata


def clean_text(text, max_length=200):
    """Remove HTML tags and hidden characters, tidy spaces, and cap the length."""
    if not isinstance(text, str):
        return ""
    text = html.unescape(text)  # "&lt;b&gt;" becomes "<b>", so the next line can remove it
    # A tag starts with a letter, "/" or "!". This keeps normal text like "P/E < 10 and > 5".
    text = re.sub(r"<[a-zA-Z/!][^>]*>", " ", text)
    # Unicode categories starting with "C" are control and invisible characters.
    text = "".join(" " if unicodedata.category(ch).startswith("C") else ch for ch in text)
    return " ".join(text.split())[:max_length]

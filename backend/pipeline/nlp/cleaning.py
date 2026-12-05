"""Step 1: clean raw RSS text (title + description)."""
from __future__ import annotations

import html
import re
import unicodedata

_TAG = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")
_SPACES = re.compile(r"\s+")


def clean(text: str) -> str:
    """NFC-normalise, drop HTML tags/URLs, collapse whitespace, lower-case."""
    text = unicodedata.normalize("NFC", html.unescape(text or ""))
    text = _URL.sub(" ", _TAG.sub(" ", text))
    return _SPACES.sub(" ", text).strip().lower()

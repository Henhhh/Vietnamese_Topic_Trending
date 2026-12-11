"""Step 3: stopword removal using data/stopwords_vi.txt (one word per line, '_' for compounds)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).with_name("data") / "stopwords_vi.txt"


@lru_cache(maxsize=1)
def load_stopwords() -> frozenset[str]:
    """The stopword list, one word per line (lines starting with # are ignored)."""
    lines = _FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(w.strip().lower() for w in lines if w.strip() and not w.startswith("#"))


def remove_stopwords(tokens: list[str]) -> list[str]:
    """The tokens that are not stopwords."""
    stop = load_stopwords()
    return [t for t in tokens if t not in stop]

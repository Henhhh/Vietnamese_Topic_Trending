"""Step 2: Vietnamese word segmentation (underthesea).

Named tokenizer.py, not tokenize.py, so it never shadows the stdlib module.
"""
from __future__ import annotations

from underthesea import word_tokenize


def tokenize(text: str) -> list[str]:
    """Compound words are joined with '_' ("hôm_nay"); punctuation stays as tokens."""
    return word_tokenize(text, format="text").split()

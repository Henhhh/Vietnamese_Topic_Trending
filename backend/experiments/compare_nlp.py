"""Comparison of the NLP steps, one change at a time (P3). Writes nothing to the database.

    pip install pyvi==0.1.1 yake==0.7.3     # only for the experiments, the app does not use them
    python -m backend.experiments.compare_nlp

All variants get the same 4,833 trial articles, the title counted three times, and change ONE step of the main
method (underthesea segmentation, the stopword list, numbers dropped, TF-IDF keywords).

Two kinds of figures, neither of which replaces a hand check of the keywords:
  clustering  single-pass as adopted (48 hours, merge 0.55, three join thresholds) on the variant's tokens;
              precision and recall on the pairs already labelled on these articles (rater 1). The pairs were
              drawn from groupings built on the main method's tokens, so they favour it.
  keywords    top 5 per article: share that are very common (in more than 2% of the articles, a stand-in for
              "too generic") and overlap with the main method's keywords.
Writes docs/labels/compare_nlp_results.csv.
"""
from __future__ import annotations

import csv
import html
import re
import time
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import yake
from pyvi import ViTokenizer
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.experiments.compare_clustering import MERGE, SHEETS, SPAN_HOURS, groups_of, measure
from backend.experiments.sweep_thresholds import SAMPLE
from backend.experiments.try_time_window import labelled, topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.cleaning import clean
from backend.pipeline.nlp.keywords import extract_keywords
from backend.pipeline.nlp.pipeline import TITLE_WEIGHT
from backend.pipeline.nlp.stopwords import load_stopwords
from backend.pipeline.nlp.tokenizer import tokenize

OUT = Path("docs/labels/compare_nlp_results.csv")
MORE_SHEETS = [Path("docs/labels/embedding_pairs.xlsx"), Path("docs/labels/method_pairs.xlsx")]
JOINS = [0.35, 0.40, 0.45]
COMMON = 0.02  # a keyword in more than this share of the articles counts as too generic
TOO_FREQUENT = 0.05  # the "drop frequent words" variant removes tokens above this share
_WORD = re.compile(r"[^\W_]+")


def syllables(text: str) -> list[str]:
    """No segmentation: the text split at spaces and punctuation."""
    return _WORD.findall(text)


def pyvi_split(text: str) -> list[str]:
    """Segmentation by pyvi; compounds are joined with '_' like underthesea's."""
    return ViTokenizer.tokenize(text).split()


def yake_terms(articles: list[dict], k: int = 5) -> list[list[str]]:
    """YAKE keywords (up to three words) from the original text, with the project's stopword list."""
    extractor = yake.KeywordExtractor(lan="vi", n=3, top=k,
                                      stopwords={w.replace("_", " ") for w in load_stopwords()})
    result = []
    for a in articles:
        text = unicodedata.normalize("NFC", html.unescape(f"{a['title']}. {a['description']}"))
        text = re.sub(r"<[^>]+>|https?://\S+", " ", text)  # keeps the case, which YAKE uses
        result.append([term.lower() for term, _ in extractor.extract_keywords(text)])
    return result


def usable(token: str, stop: frozenset[str], numbers: bool) -> bool:
    """The token filter of the main method, with the stopword list and the number rule as options."""
    return len(token) > 1 and token not in stop and (any(c.isalpha() for c in token) or
                                                     (numbers and any(c.isdigit() for c in token)))


def docs_for(articles: list[dict], split=tokenize, stop: frozenset[str] | None = None, numbers: bool = False,
             pairs: bool = False) -> list[list[str]]:
    """Tokens of every article for one variant; `pairs` adds neighbouring token pairs."""
    stop = load_stopwords() if stop is None else stop

    def content(text: str) -> list[str]:
        """Tokens of one field."""
        tokens = split(clean(text))
        kept = [t for t in tokens if usable(t, stop, numbers)]
        if pairs:
            kept += [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])
                     if usable(a, stop, numbers) and usable(b, stop, numbers)]
        return kept

    return [content(a["title"]) * TITLE_WEIGHT + content(a["description"]) for a in articles]


def without_frequent(docs: list[list[str]]) -> list[list[str]]:
    """The docs without the tokens that occur in more than TOO_FREQUENT of them."""
    df = Counter(t for d in docs for t in set(d))
    drop = {t for t, n in df.items() if n > TOO_FREQUENT * len(docs)}
    return [[t for t in d if t not in drop] for d in docs]


def top_terms(docs: list[list[str]], vectoriser: str, k: int = 5) -> list[list[str]]:
    """Keywords by plain term frequency, or by TF-IDF over tokens and token pairs."""
    if vectoriser == "tf":
        return [[t.replace("_", " ") for t, _ in sorted(Counter(d).items(), key=lambda p: (-p[1], p[0]))[:k]]
                for d in docs]
    grams = [d + [f"{a}_{b}" for a, b in zip(d, d[1:])] for d in docs]
    return extract_keywords(grams, k)


def keyword_figures(keywords: list[list[str]], base: list[list[str]], texts: list[str]) -> dict:
    """Share of generic keywords and mean overlap (Jaccard) with the main method's keywords."""
    padded = [f" {' '.join(syllables(t))} " for t in texts]
    used = Counter(k for ks in keywords for k in ks)
    share = {k: sum(f" {' '.join(syllables(k))} " in t for t in padded) / len(padded) for k in used}
    generic = sum(n for k, n in used.items() if share[k] > COMMON) / sum(used.values())
    overlap = [len(set(a) & set(b)) / len(set(a) | set(b)) for a, b in zip(keywords, base) if a or b]
    return {"generic_keywords": round(generic, 3), "overlap_with_main": round(float(np.mean(overlap)), 2)}


def main() -> None:
    """Run every variant and write the table."""
    from backend.experiments.keyword_methods import keybert_terms, textrank_terms  # needs torch

    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    texts = [clean(f"{a['title']} {a['description']}") for a in articles]
    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    pairs = {frozenset((a, b)): y for sheet in SHEETS + MORE_SHEETS
             for _, a, b, y in labelled(sheet, row_of_url) if y in ("0", "1")}
    print("labelled pairs:", len(pairs))

    tokenize("khởi động")  # load underthesea before anything is timed
    variants = [
        ("main", "main method", lambda: docs_for(articles)),
        ("segmentation", "pyvi", lambda: docs_for(articles, split=pyvi_split)),
        ("segmentation", "none (syllables)", lambda: docs_for(articles, split=syllables)),
        ("segmentation", "syllables and pairs", lambda: docs_for(articles, split=syllables, pairs=True)),
        ("stopwords", "no removal", lambda: docs_for(articles, stop=frozenset())),
        ("stopwords", "drop words in >5% of articles",
         lambda: without_frequent(docs_for(articles, stop=frozenset()))),
        ("cleaning", "keep numbers", lambda: docs_for(articles, numbers=True)),
    ]

    results, base_keywords = [], None
    for step, name, build in variants:
        start = time.perf_counter()
        docs = build()
        seconds = time.perf_counter() - start
        keywords = extract_keywords(docs)
        base_keywords = base_keywords or keywords
        matrix = vectorise(docs)
        figures = keyword_figures(keywords, base_keywords, texts)
        for join in JOINS:
            groups = groups_of(topics_for(matrix, list(times), join, MERGE, "span", SPAN_HOURS))
            row = measure(name, f"join {join}", groups, seconds, times, pairs)
            results.append({"step": step, **row, "vocabulary": matrix.shape[1], **figures})
            print(*results[-1].values(), flush=True)
        if step == "main":  # keyword methods change the keywords only, not the clustering
            for label, how in (("plain term frequency", "tf"), ("TF-IDF with pairs", "pairs")):
                extra = keyword_figures(top_terms(docs, how), base_keywords, texts)
                results.append({"step": "keywords", "method": label, **extra})
                print(*results[-1].values(), flush=True)
            start = time.perf_counter()
            found = yake_terms(articles)
            results.append({"step": "keywords", "method": "YAKE", "seconds": round(time.perf_counter() - start, 1),
                            **keyword_figures(found, base_keywords, texts)})
            print(*results[-1].values(), flush=True)
            for label, extract in (("TextRank", lambda: textrank_terms(docs)),
                                   ("KeyBERT-style", lambda: keybert_terms(articles, docs))):
                start = time.perf_counter()
                found = extract()
                results.append({"step": "keywords", "method": label,
                                "seconds": round(time.perf_counter() - start, 1),
                                **keyword_figures(found, base_keywords, texts)})
                print(*results[-1].values(), flush=True)

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]), restval="")
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()

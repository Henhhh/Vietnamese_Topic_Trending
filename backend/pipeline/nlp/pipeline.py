"""Steps 1-4 chained; writes article_keywords.

    python -m backend.pipeline.nlp.pipeline --csv in.csv --out keywords.csv   # sample, no DB
    python -m backend.pipeline.nlp.pipeline --sqlite collector.sqlite3 --out keywords.csv  # title + description
    python -m backend.pipeline.nlp.pipeline --db                              # write article_keywords
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.models import Article, ArticleKeyword
from backend.pipeline.nlp.cleaning import clean
from backend.pipeline.nlp.keywords import extract_keywords
from backend.pipeline.nlp.stopwords import remove_stopwords
from backend.pipeline.nlp.tokenizer import tokenize


TITLE_WEIGHT = 3  # title tokens count this many times, so topic words beat rare description words


def _content_tokens(text: str) -> list[str]:
    """Clean, segment and drop stopwords, one-character and non-word tokens."""
    tokens = tokenize(clean(text))
    return [t for t in remove_stopwords(tokens) if len(t) > 1 and any(c.isalpha() for c in t)]


def preprocess(title: str, description: str = "") -> list[str]:
    """Title + description -> content tokens (no punctuation, numbers, single characters or stopwords)."""
    return _content_tokens(title) * TITLE_WEIGHT + _content_tokens(description)


def keywords_for(rows: list[tuple[str, str]], k: int = 5) -> list[list[str]]:
    """rows = [(title, description), ...] -> keywords per row, same order."""
    return extract_keywords([preprocess(t, d) for t, d in rows], k)


def run(session: Session, k: int = 5) -> int:
    """Recompute keywords for every article; returns the number of rows written."""
    articles = session.execute(
        select(Article.article_id, Article.title, Article.description)
    ).all()
    keywords = keywords_for([(a.title, a.description) for a in articles], k)
    session.execute(delete(ArticleKeyword))
    session.add_all(
        ArticleKeyword(article_id=a.article_id, keyword=kw)
        for a, kws in zip(articles, keywords)
        for kw in kws
    )
    session.commit()
    return sum(len(kws) for kws in keywords)


def _read_csv(path: str) -> list[dict]:
    """Rows of a CSV file as dicts."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_sqlite(path: str) -> list[dict]:
    """Collector database: table `articles` (has description, unlike the sample CSV)."""
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute("SELECT url, title, description FROM articles")]
    finally:
        con.close()


def _write_sample(rows: list[dict], out: str, k: int) -> None:
    """P3-1 sample: title (+ description if present) -> keywords."""
    keywords = keywords_for([(r["title"], r.get("description") or "") for r in rows], k)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["url", "title", "keywords"])
        for r, kws in zip(rows, keywords):
            w.writerow([r.get("url", ""), r["title"], "; ".join(kws)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="input CSV with a title column (description optional)")
    ap.add_argument("--sqlite", help="collector SQLite file (uses title + description)")
    ap.add_argument("--out", default="keywords_sample.csv")
    ap.add_argument("--db", action="store_true", help="write article_keywords to DATABASE_URL")
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args()
    if args.csv or args.sqlite:
        rows = _read_csv(args.csv) if args.csv else _read_sqlite(args.sqlite)
        _write_sample(rows, args.out, args.k)
        print(f"wrote {args.out} ({len(rows)} articles)")
    elif args.db:
        from backend.app.db import make_session

        with make_session() as s:
            print(f"wrote {run(s, args.k)} keyword rows")
    else:
        ap.error("give --csv, --sqlite or --db")

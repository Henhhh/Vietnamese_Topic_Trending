"""Blind sheet to check keywords by hand: Precision@5 of nine keyword methods (P3).

    pip install pyvi==0.1.1 yake==0.7.3 sentence-transformers     # and torch, see compare_embeddings
    python -m backend.experiments.make_keyword_sheet

50 trial articles drawn at random. For each, the top 5 keywords of every method are merged, so a keyword is
labelled once however many methods chose it, and shuffled. The key says which methods chose it; do not open it
before labelling. Writes docs/labels/keywords.xlsx and keywords_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, PatternFill, Side

from backend.experiments.compare_nlp import docs_for, pyvi_split, syllables, top_terms, yake_terms
from backend.experiments.keyword_methods import keybert_terms, textrank_terms
from backend.experiments.sweep_thresholds import SAMPLE
from backend.pipeline.nlp.keywords import extract_keywords

ARTICLES = 50
SEED = 97
SHEET = Path("docs/labels/keywords.xlsx")
KEY = Path("docs/labels/keywords_key.csv")


def main() -> None:
    """Extract keywords nine ways, draw the articles and write the sheet and the key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    articles.sort(key=lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"]))
    base = docs_for(articles)
    methods = {
        "underthesea TF-IDF (main)": extract_keywords(base),
        "syllables": extract_keywords(docs_for(articles, split=syllables)),
        "syllables and pairs": extract_keywords(docs_for(articles, split=syllables, pairs=True)),
        "pyvi": extract_keywords(docs_for(articles, split=pyvi_split)),
        "plain term frequency": top_terms(base, "tf"),
        "TF-IDF with pairs": top_terms(base, "pairs"),
        "YAKE": yake_terms(articles),
        "TextRank": textrank_terms(base),
        "KeyBERT-style": keybert_terms(articles, base),
    }

    rng = random.Random(SEED)
    book = Workbook()
    sheet = book.active
    sheet.title = "keywords"
    sheet.append(["row_id", "article", "title", "description", "keyword", "label"])
    widths = {"A": 8, "B": 8, "C": 45, "D": 60, "E": 30, "F": 8}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    keys = []
    for number, row in enumerate(rng.sample(range(len(articles)), ARTICLES), start=1):
        chosen: dict[str, list[str]] = {}
        for name, keywords in methods.items():
            for word in keywords[row]:
                chosen.setdefault(" ".join(word.lower().split()), []).append(name)
        words = sorted(chosen)
        rng.shuffle(words)
        for position, word in enumerate(words):
            row_id = len(keys) + 1
            first = position == 0
            sheet.append([row_id, number, articles[row]["title"] if first else "",
                          articles[row]["description"].strip() if first else "", word, ""])
            cells = sheet[sheet.max_row]
            for cell in cells:
                cell.alignment = Alignment(wrap_text=cell.column_letter in "E", vertical="top")
                if first:
                    cell.border = Border(top=Side(style="medium"))
            cells[5].fill = PatternFill("solid", fgColor="FFF2CC")
            keys.append([row_id, number, word, "|".join(chosen[word])])
        # The title and description cover the whole block of the article, so they stay readable.
        top, bottom = sheet.max_row - len(words) + 1, sheet.max_row
        for column in "CD":
            sheet.merge_cells(f"{column}{top}:{column}{bottom}")
            sheet[f"{column}{top}"].alignment = Alignment(wrap_text=True, vertical="top")
    book.save(SHEET)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_id", "article", "keyword", "methods"])
        w.writerows(keys)
    print(len(keys), "keywords on", ARTICLES, "articles")


if __name__ == "__main__":
    main()

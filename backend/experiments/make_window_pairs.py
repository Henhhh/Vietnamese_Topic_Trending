"""50 pairs to confirm the best time-window setting (see try_time_window.py).

    python -m backend.experiments.make_window_pairs

Drawn uniformly from ALL same-topic pairs of the 4,833 trial articles with join 0.30, merge 0.55 and a
topic at most 48 hours long, so the share labelled 1 estimates that setting's pairwise precision.
Writes docs/labels/window_pairs.xlsx.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE
from backend.experiments.try_time_window import topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

JOIN, MERGE, SPAN_HOURS = 0.30, 0.55, 48
PAIRS = 50
SHEET = Path("docs/labels/window_pairs.xlsx")
SEED = 23


def main() -> None:
    """Draw 50 same-topic pairs of the adopted setting and write the sheet."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = [when(a).timestamp() / 3600 for a in articles]
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])
    topic = topics_for(matrix, times, JOIN, MERGE, "span", SPAN_HOURS)

    def side(prefix: str, row: int) -> dict:
        """One article of a pair as the sheet columns."""
        a = articles[row]
        return {f"{prefix}_source": a["source"], f"{prefix}_published_at": a["published_at"] or a["first_seen_at"],
                f"{prefix}_title": a["title"], f"{prefix}_description": a["description"].strip()[:250],
                f"{prefix}_url": a["url"]}

    chosen = sample_pairs(topic, PAIRS, random.Random(SEED), set())
    write_sheet([{"pair_id": i, "label": "", "note": "", **side("A", a), **side("B", b)}
                 for i, (a, b) in enumerate(chosen, start=1)], SHEET)


if __name__ == "__main__":
    main()

"""Pairs to confirm the two stricter settings of try_stricter.py before one is adopted.

    python -m backend.experiments.make_stricter_pairs

50 pairs are drawn uniformly from ALL same-topic pairs of the 4,833 trial articles at each setting, so the
share labelled 1 estimates that setting's pairwise precision. The draws are independent: a pair that both
settings put together may be drawn twice, and then it is one row labelled once and counted for both.
The rows are shuffled; do not open the key before labelling.
Writes docs/labels/stricter_pairs.xlsx and stricter_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE
from backend.experiments.try_time_window import PRECISION, labelled, topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

# name, join, merge, span hours
SETTINGS = [("span 36 h", 0.30, 0.55, 36), ("join 0.40", 0.40, 0.55, 48)]
PER_SETTING = 50
SHEET = Path("docs/labels/stricter_pairs.xlsx")
KEY = Path("docs/labels/stricter_pairs_key.csv")
EARLIER = [PRECISION, Path("docs/labels/window_pairs.xlsx")]
SEED = 31


def main() -> None:
    """Draw 50 same-topic pairs for each of the two stricter settings, shuffle them, write the sheet and key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    rng = random.Random(SEED)
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = [when(a).timestamp() / 3600 for a in articles]
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])

    settings_of: dict[frozenset, list[str]] = {}
    order: list[tuple[int, int]] = []
    for name, join, merge, span in SETTINGS:
        topic = topics_for(matrix, times, join, merge, "span", span)
        for a, b in sample_pairs(topic, PER_SETTING, rng, set()):
            pair = frozenset((a, b))
            if pair not in settings_of:
                order.append((a, b))
            settings_of.setdefault(pair, []).append(name)
    rng.shuffle(order)

    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    seen = {frozenset((a, b)) for path in EARLIER for _, a, b, _ in labelled(path, row_of_url)}

    def side(prefix: str, row: int) -> dict:
        """One article of a pair as the sheet columns."""
        a = articles[row]
        return {f"{prefix}_source": a["source"], f"{prefix}_published_at": a["published_at"] or a["first_seen_at"],
                f"{prefix}_title": a["title"], f"{prefix}_description": a["description"].strip()[:250],
                f"{prefix}_url": a["url"]}

    write_sheet([{"pair_id": i, "label": "", "note": "", **side("A", a), **side("B", b)}
                 for i, (a, b) in enumerate(order, start=1)], SHEET)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair_id", "settings"])
        w.writerows([i, "|".join(settings_of[frozenset(p)])] for i, p in enumerate(order, start=1))
    print(len(order), "rows;", sum(len(v) > 1 for v in settings_of.values()), "drawn by both settings;",
          sum(frozenset(p) in seen for p in order), "already labelled in an earlier sheet")


if __name__ == "__main__":
    main()

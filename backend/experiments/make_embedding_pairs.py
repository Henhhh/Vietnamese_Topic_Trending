"""Pairs to measure the precision of two embedding settings before one is considered (P4-7).

    python -m backend.experiments.make_embedding_pairs     # needs torch and sentence-transformers

50 pairs are drawn uniformly from ALL same-topic pairs of the 4,833 trial articles for single-pass on
vietnamese-sbert vectors at join 0.55 and at join 0.65 (48 hours), so the share labelled 1 estimates each
setting's pairwise precision. A pair drawn by both settings is one row, counted for both. The rows are
shuffled; do not open the key before labelling.
Writes docs/labels/embedding_pairs.xlsx and embedding_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from backend.experiments.compare_embeddings import MODEL, segmented, single_pass_topics
from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE

JOINS = [0.55, 0.65]
PER_SETTING = 50
SHEET = Path("docs/labels/embedding_pairs.xlsx")
KEY = Path("docs/labels/embedding_pairs_key.csv")
SEED = 59


def main() -> None:
    """Encode the trial articles, group them at both settings, draw the pairs and write sheet and key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    rng = random.Random(SEED)
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    texts = [segmented(a["title"], a["description"]) for a in articles]
    vectors = SentenceTransformer(MODEL, device="cpu").encode(texts, batch_size=32, normalize_embeddings=True)

    settings_of: dict[frozenset, list[str]] = {}
    order: list[tuple[int, int]] = []
    for join in JOINS:
        groups = single_pass_topics(vectors, times, join)
        topic = {row: i for i, rows in enumerate(groups) for row in rows}
        for a, b in sample_pairs(topic, PER_SETTING, rng, set()):
            pair = frozenset((a, b))
            if pair not in settings_of:
                order.append((a, b))
            settings_of.setdefault(pair, []).append(f"sbert join {join}")
    rng.shuffle(order)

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
    print(len(order), "rows;", sum(len(v) > 1 for v in settings_of.values()), "drawn by both settings")


if __name__ == "__main__":
    main()

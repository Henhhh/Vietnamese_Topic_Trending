"""100 more pairs to label: how often are two articles the system puts together really one event?

    python -m backend.experiments.make_precision_pairs

The 300 pairs cannot answer this for a looser threshold, because it creates same-topic pairs they never
sampled. Here 50 pairs are drawn uniformly from ALL same-topic pairs of the 4,833 trial articles at each of
two settings, so the share labelled 1 estimates that setting's pairwise precision (big topics hold most
pairs, so they weigh most). The two are shuffled together; do not open the key before labelling.
Writes docs/labels/precision_pairs.xlsx and precision_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from collections import Counter
from datetime import datetime
from pathlib import Path

from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE, topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

SETTINGS = [(0.45, 0.60), (0.30, 0.55)]  # (join, merge): current, looser
PER_SETTING = 50
SHEET = Path("docs/labels/precision_pairs.xlsx")
KEY = Path("docs/labels/precision_pairs_key.csv")
SEED = 11


def sample_pairs(topic: dict[int, int], n: int, rng: random.Random, taken: set) -> list[tuple[int, int]]:
    """n distinct pairs, uniform over every pair of rows that share a topic."""
    groups: dict[int, list[int]] = {}
    for row, t in topic.items():
        groups.setdefault(t, []).append(row)
    members = list(groups.values())
    weights = [len(m) * (len(m) - 1) for m in members]
    pairs: list[tuple[int, int]] = []
    while len(pairs) < n:
        a, b = rng.sample(rng.choices(members, weights)[0], 2)
        if frozenset((a, b)) not in taken:
            taken.add(frozenset((a, b)))
            pairs.append((a, b))
    return pairs


def main() -> None:
    """Draw 50 same-topic pairs for each setting, shuffle them, write the sheet and key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    rng = random.Random(SEED)
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    articles.sort(key=lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"]))
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])

    taken: set = set()
    chosen = []
    for join, merge in SETTINGS:
        chosen += [(join, merge, a, b) for a, b in sample_pairs(topics_for(matrix, join, merge), PER_SETTING, rng, taken)]
    rng.shuffle(chosen)

    def side(prefix: str, row: int) -> dict:
        """One article of a pair as the sheet columns."""
        a = articles[row]
        return {f"{prefix}_source": a["source"], f"{prefix}_published_at": a["published_at"] or a["first_seen_at"],
                f"{prefix}_title": a["title"], f"{prefix}_description": a["description"].strip()[:250],
                f"{prefix}_url": a["url"]}

    rows = [{"pair_id": i, "label": "", "note": "", **side("A", a), **side("B", b)}
            for i, (_, _, a, b) in enumerate(chosen, start=1)]
    write_sheet(rows, SHEET)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair_id", "join", "merge"])
        w.writerows([i, join, merge] for i, (join, merge, _, _) in enumerate(chosen, start=1))
    print(Counter((join, merge) for join, merge, _, _ in chosen))


if __name__ == "__main__":
    main()

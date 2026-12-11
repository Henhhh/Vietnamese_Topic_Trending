"""Builds the 300 article pairs to label by hand (P4-4, P4-6), from the 7-day trial articles only.

    python -m backend.experiments.make_label_pairs

Writes to docs/labels/:
  pairs_to_label.csv  (now replaced by .xlsx, see pairs_to_xlsx.py) what the raters open: two articles per row, no system output, an empty `label`.
  pairs_key.csv       the stratum, topic ids and cosine of every pair. Do not open it while labelling.

Stratified, because random pairs are almost all "different event" and would say nothing about errors:
  merged   100  pairs the system put in the SAME topic, at most 3 per topic  (finds wrong merges)
  split    120  pairs in DIFFERENT topics (or unassigned) with cosine 0.30-0.80  (finds wrong splits)
  random    80  random pairs in different topics  (easy negatives, to anchor the scores)
Report precision and recall per stratum, not one pooled number: the strata are not equally common.
"""
from __future__ import annotations

import csv
import random
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Article, TopicArticle
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

TRIAL_END = "2026-11-28T08:47:06.139155+00:00"  # first_seen_at before this = the 4,833 trial articles
SIZES = {"merged": 100, "split": 120, "random": 80}
MAX_USES = 2  # one article appears in at most this many pairs
MAX_PER_TOPIC = 3  # "merged" pairs per topic, so a few huge topics do not fill the sample
OUT = Path("docs/labels")
SEED = 7


def main() -> None:
    """Draw the 300 pairs (merged, split, random) and write the CSV and key."""
    rng = random.Random(SEED)
    with make_session() as s:
        articles = s.execute(select(Article).order_by(Article.effective_at, Article.article_id)).scalars().all()
        topic_of = dict(s.execute(select(TopicArticle.article_id, TopicArticle.topic_id)).all())
    matrix = vectorise([preprocess(a.title, a.description) for a in articles])
    cutoff = datetime.fromisoformat(TRIAL_END)
    trial = [i for i, a in enumerate(articles) if a.first_seen_at < cutoff]
    print("trial articles:", len(trial))

    sub = matrix[trial].astype(np.float32)
    sim = (sub @ sub.T).toarray()
    np.fill_diagonal(sim, 0)
    topic = [topic_of.get(articles[i].article_id) for i in trial]
    n = len(trial)
    t = np.array([-1 if x is None else x for x in topic])
    same = (t[:, None] == t[None, :]) & (t[:, None] >= 0)

    iu = np.triu_indices(n, k=1)
    s_all, same_all = sim[iu], same[iu]
    pools = {
        "merged": np.flatnonzero(same_all),
        "split": np.flatnonzero(~same_all & (s_all >= 0.30) & (s_all < 0.80)),
        "random": np.flatnonzero(~same_all),
    }
    uses: Counter = Counter()
    chosen: list[tuple[str, int, int]] = []
    for stratum, size in SIZES.items():
        candidates = list(pools[stratum])
        rng.shuffle(candidates)
        taken, per_topic = 0, Counter()
        for k in candidates:
            a, b = int(iu[0][k]), int(iu[1][k])
            if uses[a] >= MAX_USES or uses[b] >= MAX_USES:
                continue
            if stratum == "merged":
                if per_topic[topic[a]] >= MAX_PER_TOPIC:
                    continue
                per_topic[topic[a]] += 1
            uses[a] += 1
            uses[b] += 1
            chosen.append((stratum, a, b))
            taken += 1
            if taken == size:
                break
        print(f"{stratum}: {taken} pairs (pool {len(candidates)})")

    rng.shuffle(chosen)
    OUT.mkdir(parents=True, exist_ok=True)
    side = lambda a: [articles[trial[a]].source_code, articles[trial[a]].effective_at.isoformat(),
                         articles[trial[a]].title, articles[trial[a]].description.strip()[:250],
                         articles[trial[a]].url]
    header_side = lambda p: [f"{p}_source", f"{p}_published_at", f"{p}_title", f"{p}_description", f"{p}_url"]
    with open(OUT / "pairs_to_label.csv", "w", encoding="utf-8-sig", newline="") as f1, \
         open(OUT / "pairs_key.csv", "w", encoding="utf-8-sig", newline="") as f2:
        w1, w2 = csv.writer(f1), csv.writer(f2)
        w1.writerow(["pair_id", *header_side("A"), *header_side("B"), "label", "note"])
        w2.writerow(["pair_id", "stratum", "A_topic_id", "B_topic_id", "same_topic", "cosine"])
        for pid, (stratum, a, b) in enumerate(chosen, start=1):
            if rng.random() < 0.5:  # random order, so position gives nothing away
                a, b = b, a
            w1.writerow([pid, *side(a), *side(b), "", ""])
            w2.writerow([pid, stratum, topic[a] or "", topic[b] or "", int(same[a][b]), f"{sim[a][b]:.3f}"])
    print("wrote", len(chosen), "pairs to", OUT)


if __name__ == "__main__":
    main()

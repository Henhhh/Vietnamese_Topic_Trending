# Topic detection: handover (P4-8)

What the clustering step does, how to run it again, how well it works and where it is weak. Code is in `backend/pipeline/clustering/`. Only the main method is built; of the comparisons in [METHOD_COMPARISON.md](METHOD_COMPARISON.md), the thresholds and the time window were tried (below).

## What goes in and out

| | |
|---|---|
| Input | `articles.title`, `articles.description`, `articles.effective_at` (publish time, or first seen) |
| Output 1 | `topics`: `title`, `keywords` (3 labels), `representative_article_id`, `first_seen_at`, `updated_at` |
| Output 2 | `topic_articles`: which topic an article belongs to (at most one) |
| API | `GET /api/topics`, `/api/topics/{topic_id}` (with `representative_article`), `/api/topics/{topic_id}/articles` |

## How it works

| Step | File | What it does |
|---|---|---|
| 1. Representation | `pipeline.py` `vectorise` | TF-IDF over the NLP tokens of all articles (title counts 3 times, a term must be in 2 articles) |
| 2. Single pass | `algorithms.py` `single_pass` | In time order, an article joins the nearest topic if the cosine to its centre is at least **0.40**, else it starts a new group |
| 3. Time limit | same | A topic's first and last article are at most **48 hours** apart |
| 4. Merge | `algorithms.py` `merge_close` | Topics whose centres have cosine at least **0.55** are joined, if the result still fits in 48 hours |
| 5. Output | `pipeline.py` | A group becomes a topic at 2 articles; the representative is the article nearest the centre and gives the title; the labels come from `nlp/labels.py` |

The three numbers are `THRESHOLD`, `MERGE_THRESHOLD` and `MAX_SPAN_HOURS` in `pipeline.py`.

**Stable `topic_id`.** A run keeps every existing topic and its articles; only articles without a topic are clustered, and they first try to join an existing one. When two topics merge, the lowest id survives, and the scores of the other are deleted.

## Run it again

From the repo root, with the Python 3.12 environment of [NLP_HANDOVER.md](NLP_HANDOVER.md):

```powershell
python -m backend.pipeline.clustering.pipeline --db --dry-run   # print sizes, write nothing
python -m backend.pipeline.clustering.pipeline --db             # topics, topic_articles
python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3   # the whole flow
```

Tests: `pytest backend/pipeline`.

Changing a threshold does not regroup articles that already have a topic. To regroup everything, back up the database, delete the rows of `topic_scores`, `topic_hourly_counts`, `topic_articles` and `topics`, and run the flow. Old topic links stop working and the score history is lost.

## The data on 11 December 2026 (join 0.40, in use)

After regrouping from the start with the new threshold: 11,973 articles, 2,030 topics holding 6,488 of them (54%); the largest topic has 50 articles and none spans more than 48 hours.

| Articles per topic | Topics |
|---|---|
| 2 | 1,157 |
| 3 to 5 | 697 |
| 6 to 10 | 138 |
| 11 to 20 | 29 |
| 21 or more | 9 |

The rest of this section is the data of 9 December 2026 with join 0.30, kept for comparison. The topics were regrouped on 11 December, so the old topic links and score history are gone (a backup was taken first).

## The data on 9 December 2026 (join 0.30)

After regrouping from the start: 10,279 articles, 1,929 topics holding 7,048 of them (69%).

| Articles per topic | Topics |
|---|---|
| 2 | 968 |
| 3 to 5 | 712 |
| 6 to 10 | 182 |
| 11 to 20 | 52 |
| 21 or more (largest: 60) | 15 |

1,494 topics (77%) have articles from at least 2 sources. Checked for P4-5: every topic has a representative article that is one of its members and gives its title, every topic has labels and at least 2 articles, and the 50 topics ranked first return a representative article and an article list through the API.

## Evaluation

Hand labels by one rater, "same event" or "different event" from title and description. The full table, the files and the limits are in [labels/README.md](labels/README.md).

| Setting | Same-topic pairs that are one event |
|---|---|
| 0.45 / 0.6, no time limit (first version) | 49% (24 of 49, 95% CI 36-63%) |
| 0.30 / 0.55, no time limit | 43% (30-57%) |
| 0.30 / 0.55, 48 hours (until 11 December) | 68% (34 of 50, 54-79%) |
| 0.30 / 0.55, 36 hours | 84% (41 of 49, 71-91%) |
| **0.40 / 0.55, 48 hours (in use)** | **86%** (43 of 50, 74-93%) |
| **The same, on the app's own topics, articles after the trial** | **92%** (45 of 49, 81-97%) |

- The first 300 pairs gave 73% for pairs the first version had grouped. They take at most 3 pairs per topic, so they hide how bad the large topics were; the uniform samples above are the better measure.
- Lowering the thresholds alone does not help: long stories (a football tournament, the gold price) chain into one large topic. A limit on how long a topic runs does; closing a topic that goes quiet does not, because those stories publish every few hours.

Re-run the experiments (they use the fixed 4,833 articles in `samples/` and write nothing to the database):

```powershell
python -m backend.experiments.sweep_thresholds    # labels/sweep_results.csv
python -m backend.experiments.try_time_window     # labels/window_results.csv
```

## Known weak points

1. **The accepted minimum is 75%** (team decision, 11 December 2026). On the app's own topics (`app_pairs.xlsx`, 12 December 2026) the precision is 92% with a lower bound of 81%, so the minimum is met. It is one rater's: on an earlier sheet a second rater found only 34% where the first found 86% (kappa 0.18, mostly a stricter reading of "same event"), and no second rater has labelled the app pairs.
2. **The 92% was measured just after a full regrouping.** The app then adds to its topics run by run, and those later joins are not measured. A stricter join also leaves more articles in no topic (46% of the 4,833, against 31% before).
3. **Each run joins more of the leftover articles.** Right after regrouping, a dry run with no new article would still add 206 of the 3,000 ungrouped articles to existing topics, because their centres have changed. The effect of these later joins on precision is not measured.
4. **A story longer than 48 hours becomes several topics**, and the 7-day range has mostly no growth percentage.
5. **Recall is not known.** It was only measured on pairs sampled from the first version.
6. **Speed grows with the database.** Every run re-tokenises all articles and fits TF-IDF again: about 40 seconds for this step on 10,279 articles.
7. **Word segmentation errors** of the NLP step carry into the vectors and labels (see [NLP_HANDOVER.md](NLP_HANDOVER.md)).

## Not done

Embeddings (P4-7), agglomerative or HDBSCAN clustering, keeping `topic_id` by article overlap, and a second rater for agreement (Cohen's kappa). A second rater on `app_pairs.xlsx` is the cheapest way to see whether the 92% holds.

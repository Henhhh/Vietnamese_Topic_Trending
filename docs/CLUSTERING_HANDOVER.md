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

## Method comparison: pre-screen (12 December 2026)

`python -m backend.experiments.compare_clustering` runs the other methods on the 4,833 trial articles with the same vectors and the 48-hour rule ([labels/compare_results.csv](labels/compare_results.csv)). Precision and recall are on 546 pairs already labelled (rater 1). Those pairs were drawn from single-pass groupings, so the figures **favour single-pass and only say which methods deserve new labels**.

| Method (setting) | Precision | Recall | Articles in topics | Longest topic |
|---|---|---|---|---|
| **single-pass, join 0.40 (in use)** | 0.86 | 0.48 | 54% | 48 h |
| single-pass, join 0.45 | 0.90 | 0.37 | 46% | 48 h |
| TF-IDF with bigrams, join 0.40 | 0.87 | 0.26 | 46% | 48 h |
| agglomerative average, distance 0.7 | 0.88 | 0.43 | 67% | 69 h |
| agglomerative average, distance 0.8 | 0.86 | 0.58 | 83% | 84 h |
| agglomerative complete, distance 0.8 | 0.88 | 0.31 | 82% | 48 h |
| HDBSCAN eom | 0.88 | 0.24 | 67% | 242 h |

- Bigrams and HDBSCAN find far fewer of the labelled same-event pairs at about the same precision.
- Agglomerative with average linkage is the one worth labelling: it groups more articles at a similar precision. It breaks the 48-hour rule, and it is a batch method, while the app adds articles run by run and keeps `topic_id`; adopting it would need a new way of matching topics between runs.

**New pairs for four of these settings, labelled on 14 December** (rater 1, `labels/method_pairs.xlsx`, made by `python -m backend.experiments.make_method_pairs`; 50 pairs drawn uniformly from all same-topic pairs of each, labelled without knowing the method):

| Method (setting) | Same-topic pairs that are one event | Recall (pre-screen) | Articles in topics (pre-screen) |
|---|---|---|---|
| **single-pass, join 0.40 (in use, sheet of 9 December)** | **86%** (43 of 50, 74-93%) | 0.48 | 54% |
| TF-IDF with bigrams, join 0.40 | 88% (44 of 50, 76-94%) | 0.26 | 46% |
| HDBSCAN eom | 86% (43 of 50, 74-93%) | 0.24 | 67% |
| agglomerative average, distance 0.8 | 84% (42 of 50, 71-92%) | 0.58 | 83% |
| agglomerative complete, distance 0.8 | 78% (39 of 50, 65-87%) | 0.31 | 82% |

- All four reach the 75% minimum (the lower bound of agglomerative complete does not). The intervals overlap, so none can be told apart from the method in use on precision.
- Agglomerative average is the strongest alternative: about the same precision, more labelled same-event pairs found and more articles in topics, on recall figures that favour single-pass. Its longest topic is 84 hours and it regroups everything at once, so the app keeps single-pass, which adds articles run by run and keeps `topic_id`.
- Bigrams and HDBSCAN eom keep the precision but find about half as many of the same-event pairs.

**DBSCAN and KMeans (pre-screen, 14 December).** Two widely used methods, run by the same script on the same pairs. DBSCAN takes the same distances as agglomerative; `eps` is its radius. KMeans cannot hold a time limit, so it runs separately on consecutive 48-hour blocks, with the number of clusters set to the articles in the block divided by `size`; an event that crosses a block edge is split.

| Method (setting) | Precision | Recall | Articles in topics | Longest topic | Largest topic |
|---|---|---|---|---|---|
| **single-pass, join 0.40 (in use)** | 0.86 | 0.48 | 54% | 48 h | 49 |
| DBSCAN, eps 0.4 | 0.91 | 0.22 | 28% | 166 h | 33 |
| DBSCAN, eps 0.5 | 0.82 | 0.56 | 42% | 238 h | 151 |
| DBSCAN, eps 0.6 | 0.72 | 0.77 | 58% | 285 h | 267 |
| KMeans, size 3 | 0.89 | 0.27 | 94% | 48 h | 20 |
| KMeans, size 8 | 0.84 | 0.36 | 100% | 48 h | 44 |

- DBSCAN chains: from eps 0.5 up, one article links to the next and topics run for days past the 48-hour rule.
- KMeans puts almost every article in a topic, because it has no notion of noise, and `K` has to be chosen in advance.
- The pairs favour single-pass, so the rows above only say what deserves new labels. `labels/common_pairs.xlsx` (made by `python -m backend.experiments.make_common_pairs`) holds 50 uniform pairs each for DBSCAN eps 0.5 and KMeans size 8, the settings with the most recall at 0.80 precision or more.

**New pairs, labelled on 15 December** (rater 1, on the laptop, without knowing the method):

| Method (setting) | Same-topic pairs that are one event | Recall (pre-screen) | Articles in topics (pre-screen) |
|---|---|---|---|
| **single-pass, join 0.40 (in use)** | **86%** (43 of 50, 74-93%) | 0.48 | 54% |
| DBSCAN, eps 0.5 | 54% (27 of 50, 40-67%) | 0.56 | 42% |
| KMeans, size 8 | 16% (8 of 50, 8-29%) | 0.36 | 100% |

- **Both are below the 75% minimum, and clearly so:** the upper bounds (67% and 29%) do not reach it. Their pre-screen precision (0.82 and 0.84) was far too high, because the old pairs were drawn from single-pass groupings and say little about groupings that are very different from it.
- DBSCAN chains articles into very large topics (151 articles, 238 hours), and most random pairs fall inside them. KMeans has to put every article somewhere and cuts at fixed block edges, so most of its pairs are unrelated articles.
- These two are therefore not alternatives to the method in use. Only agglomerative average (84%) remains a candidate, and the app keeps single-pass for the reasons above.

**Embeddings (P4-7).** `python -m backend.experiments.compare_embeddings` replaces only the article vectors with those of `keepitreal/vietnamese-sbert` ([labels/compare_embeddings_results.csv](labels/compare_embeddings_results.csv)); the same warning about the labelled pairs applies.

| Method (setting) | Precision | Recall | Articles in topics | Longest topic |
|---|---|---|---|---|
| sbert single-pass, join 0.55 | 0.87 | 0.53 | 75% | 48 h |
| sbert single-pass, join 0.60 | 0.87 | 0.49 | 67% | 48 h |
| sbert single-pass, join 0.65 | 0.90 | 0.41 | 61% | 48 h |
| sbert agglomerative average, distance 0.5 | 0.90 | 0.50 | 80% | 77 h |

- On the labelled pairs, sbert single-pass at 0.55 is at least as good as the method in use on both figures, puts far more articles in topics, keeps the 48-hour rule and stays incremental. It creates about three times as many same-topic pairs (21,523 against 7,551), most of them never labelled, so those figures overstate it (see the next bullet).
- **New pairs, labelled on 12 December** (rater 1, `labels/embedding_pairs.xlsx`): join 0.55 gives 74% (37 of 50, 60-84%), under the 75% minimum; join 0.65 gives 86% (43 of 50, 74-93%), the same as TF-IDF at 0.40 on the same articles. At 0.65 it puts 61% of the articles in topics against 54%. With 50 pairs per setting the intervals are wide and the two cannot be told apart from TF-IDF on precision. The app keeps TF-IDF.
- Cost: encoding 4,833 articles took 7 minutes on the CPU (a run would only have to encode new articles, but the vectors must then be stored), and the pipeline would need torch. The model card declares no licence; check that before using it in the app.

## Known weak points

1. **The accepted minimum is 75%** (team decision, 11 December 2026). On the app's own topics (`app_pairs.xlsx`, 12 December 2026) the precision is 92% with a lower bound of 81%, so the minimum is met. It is one rater's: on an earlier sheet a second rater found only 34% where the first found 86% (kappa 0.18, mostly a stricter reading of "same event"), and no second rater has labelled the app pairs.
2. **The 92% was measured just after a full regrouping.** The app then adds to its topics run by run, and those later joins are not measured. A stricter join also leaves more articles in no topic (46% of the 4,833, against 31% before).
3. **Each run joins more of the leftover articles.** Right after regrouping, a dry run with no new article would still add 206 of the 3,000 ungrouped articles to existing topics, because their centres have changed. The effect of these later joins on precision is not measured.
4. **A story longer than 48 hours becomes several topics**, and the 7-day range has mostly no growth percentage.
5. **Recall is not known.** It was only measured on pairs sampled from the first version.
6. **Speed grows with the database.** Every run re-tokenises all articles and fits TF-IDF again: about 40 seconds for this step on 10,279 articles.
7. **Word segmentation errors** of the NLP step carry into the vectors and labels (see [NLP_HANDOVER.md](NLP_HANDOVER.md)).

## Not done

Other embedding models, keeping `topic_id` by article overlap, and a second rater for agreement (Cohen's kappa). A second rater on `app_pairs.xlsx` is the cheapest way to see whether the 92% holds.

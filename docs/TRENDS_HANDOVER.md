# Trend analysis: handover (P5-8)

The formula, what was measured, how to run it again and where it is weak. Code is in `backend/pipeline/trends/`; the time windows and article counts are shared with the API (`backend/app/queries.py`).

## What goes in and out

| | |
|---|---|
| Input | `topics`, `topic_articles` and each article's `effective_at` and source |
| Output | `topic_scores(topic_id, run_id, score, status)`: one row per topic with an article in the latest 24 hours |
| Shown by the API | the 24-hour score and status; article count, source count, growth and timeline of the chosen range |

## The score

0 to 100, always over the latest 24 hours. Each part is scaled to 0..1 first (`scoring.py`):

| Part | Weight | Value |
|---|---|---|
| Growth | 0.4 | growth against the previous period, cut to 0..+200%, divided by 200%; 0 when unknown or falling |
| Article count | 0.3 | log(1 + count) / log(1 + largest count) |
| Sources | 0.2 | distinct sources / 4 |
| Novelty | 0.1 | 1 if the topic is new, else 0 |

It is a relative index, not a probability: the count part depends on the biggest topic of that day.

Status, in this order: **new** if the topic's first article is inside the window; otherwise **rising** at +50% or more, **falling** at -30% or less, **stable** in between and when growth is unknown.

## Growth per range (P5-4)

`growth = (count - previous) / previous`. No percentage is given when the previous period has fewer than `MIN_BASELINE` = 3 articles (`backend/app/config.py`) or the topic is new.

| Range | Current period | Compared with | Example, data as of 09/12 03:00 |
|---|---|---|---|
| 6 giờ | the last 6 hourly buckets | the same hours one day earlier | 08/12 22:00 to 03:00, against 07/12 22:00 to 08/12 03:00 |
| 24 giờ | the last 12 two-hour buckets | the period of equal length just before | from 08/12 04:00, 23 hours, against the 23 hours before |
| 7 ngày | the last 7 calendar days | the period of equal length just before | from 03/12 00:00, against the same length before |

The last bucket is usually incomplete, so the current period is a little shorter than the name; the previous period is cut to the same length.

## What the data gave on 9 December 2026

Data as of 03:00, after the topics were regrouped. Every listed topic's article count and percentage matched a direct count in the database, in all three ranges.

| Range | Topics listed | With a growth percentage |
|---|---|---|
| 6 giờ | 13 | 0 |
| 24 giờ | 178 | 21 |
| 7 ngày | 178 | 0 |

- Status over 24 hours: 89 stable, 71 new, 15 falling, 3 rising. Scores from 13 to 87.
- `MIN_BASELINE`: of the 107 active topics that are not new, 37 had at least 2 articles in the previous period, 21 at least 3, 11 at least 5. The value 3 is a judgement: with 2, going from 2 to 4 articles reads as +100%.
- The 7-day range has no percentage because a topic covers at most 48 hours ([CLUSTERING_HANDOVER.md](CLUSTERING_HANDOVER.md)). 6 giờ had none in the early morning, when few articles are published; other hours were not checked.

## Keyword trends

`GET /api/keywords` counts articles per keyword (`article_keywords`) in the chosen range and against the same baseline as topics, so a 7-day trend exists even though a topic lasts at most 48 hours. Shown as "Từ khóa nổi bật" on the Overview page. Details: [API.md](API.md).

On 11 December 2026, 7 days: 1,138 keywords had at least 5 articles; the highest growth was pickleball (+700%), fed (+550%) and quốc phòng (+417%). Weak points: generic words ("dàn", "ưu tiên", "chặn") can rank high on a small count, "tphcm" and "tp.hcm" are counted separately, and no stopword list is applied to the ranking. Not checked by hand, and it is not part of the score.

## Ablation: one part left out (21 December 2026)

`python -m backend.experiments.ablate_trend` (reads the database, [labels/ablation_results.csv](labels/ablation_results.csv)) scores the topics at 20:00 on the 13 evenings between 24 November and 21 December whose previous 48 hours were collected without a break longer than 2 hours.

| Variant | Of the full score's top 10, still in the top 10 | Rank correlation over all active topics (Spearman) |
|---|---|---|
| without growth | 9.7 | 1.00 |
| without article count | 8.8 | 0.94 |
| without sources | 8.2 | 0.96 |
| without novelty | 7.2 | 0.85 |
| equal weights (0.25 each) | 8.6 | 0.95 |

- **Growth has the largest weight and the smallest effect.** Only about 1% of the topics active on an evening have growth above 0 (59% are new, and most others have fewer than 3 articles in the previous period), so for nearly every topic the part is 0.
- Novelty moves the ranking most, then sources, then article count.
- Equal weights keep about 9 of the 10 topics, so the list does not hang on the exact weights.
- **This says which parts matter, not which weights are best.** The ratings of P5-7 cannot settle that: each variant puts some never-rated topics in its top 10, and on the rated ones the variants differ by only a few topics (see the CSV). The topics have also changed a little since the rating: 44 of the 50 rated top-10 entries of the score come out the same.
- The app keeps the weights.

## Run it again

```powershell
python -m backend.pipeline.trends.pipeline --db --dry-run   # print the ranking, write nothing
python -m backend.pipeline.trends.pipeline --db             # a new run with topic_scores
python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3   # the whole flow
```

Tests: `pytest backend/pipeline`.

Every run adds rows, so `topic_scores` is the score history. Nothing reads the history yet, and it started again on 9 December when the topics were regrouped.

## Known weak points

1. **The weights and the status thresholds are guesses.** Two raters preferred the score's top 10 to the article-count top 10 ([P5-7 results](labels/README.md#results-14-december-2026): precision@10 0.78 against 0.72, and 0.68 against 0.50), but no experiment shows that these weights are the best ones.
2. **Few topics have a percentage**, so growth, the heaviest part of the score, is 0 for most of them.
3. **"New" is generous.** A story that runs longer than 48 hours continues as a new topic and is called new again (71 of 178 on 9 December).
4. **No time-of-day correction.** News volume differs between day and night; only the 6-hour range compares like hours.
5. **Gaps in collection distort growth.** When the collector has stopped, articles published then may be missing from the previous period.

## Not done

The other methods in [METHOD_COMPARISON.md](METHOD_COMPARISON.md): moving average, smoothed ratio, z-score, time decay.

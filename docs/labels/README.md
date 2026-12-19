# Labelling 300 article pairs

Used for P4-4 and P4-6 (are topics wrongly merged or split?) and to pick the cosine thresholds. Proposal, like the rest of [METHOD_COMPARISON.md](../METHOD_COMPARISON.md).

## What to do

1. Open `pairs_to_label.xlsx` in Excel (the same pairs laid out for reading: label and note next to the pair number, titles and descriptions side by side, `label` has a 1 / 0 / u drop-down; made by `python -m backend.experiments.pairs_to_xlsx`). It replaces the old `pairs_to_label.csv`. Do not rebuild the pairs: `make_label_pairs` reads the topics now in the database, which were regrouped on 9 December 2026, so it would draw different ones (the original CSV is in git history). Do **not** open `pairs_key.csv` until you have finished: it shows what the system decided.
2. For each pair, read the two titles (and descriptions if the title is not enough). Fill the `label` column:

| Label | Meaning | Example |
|---|---|---|
| `1` | Same event: the same thing happening, or two developments of one story | "Jensen Huang rời Nvidia" and "CEO tạm quyền Nvidia là ai" |
| `0` | Different event, even if the subject is the same | "Giá vàng 23/11" and "Giá vàng 28/11"; two different matches of one tournament |
| `u` | Cannot tell from the title and description | |

3. Use `note` for anything odd. Do not open the article links unless you must: the system only sees the title and RSS description, so judge from those.

For agreement between raters (Cohen's kappa), a second person labels a copy of the file (`pairs_to_label_rater2.xlsx`) without looking at the first person's answers.

## How the pairs were chosen

300 pairs from the 4,833 trial articles (first seen before 28 Nov 2026 08:47 UTC), made by `python -m backend.experiments.make_label_pairs` with a fixed seed. Random pairs are almost all "different event", so the sample is stratified:

| Stratum | Pairs | What it tests |
|---|---|---|
| `merged` | 100 | Pairs the system put in the same topic (at most 3 per topic): wrong merges |
| `split` | 120 | Pairs in different topics (or one unassigned) with cosine 0.30–0.80: wrong splits |
| `random` | 80 | Random pairs in different topics: easy "different event" cases |

Report precision and recall **per stratum**; the strata are not equally common in the real data, so one pooled number would mislead. The labels of 1 = same event are the ground truth for the clustering; the key file (`pairs_key.csv`) is used only after labelling.

## Results (9 December 2026)

One rater for all three sets. Pair 5 of the 300 and pair 43 of the 50 were discussed with an AI assistant, and the rater saw that assistant's view of pairs 1-9 of the 300.

| Set | Pairs | Same event | What it says |
|---|---|---|---|
| `pairs_to_label.xlsx`, `merged` stratum | 100 | 73 | pairs grouped by 0.45 / 0.6 (at most 3 per topic, so big topics count little) |
| `pairs_to_label.xlsx`, `split` stratum | 120 | 70 | pairs that setting kept apart |
| `pairs_to_label.xlsx`, `random` stratum | 80 | 0 | easy negatives |
| `precision_pairs.xlsx`, 0.45 / 0.6 | 50 (1 `u`) | 24 | **49%** pairwise precision (95% CI 36-63%) |
| `precision_pairs.xlsx`, 0.30 / 0.55 | 50 (1 `u`) | 21 | 43% (30-57%) |
| `window_pairs.xlsx`, 0.30 / 0.55, topic at most 48 h | 50 | 34 | **68%** (54-79%) |
| `stricter_pairs.xlsx`, 0.30 / 0.55, topic at most 36 h | 49 (1 `u`) | 41 | **84%** (71-91%) |
| `stricter_pairs.xlsx`, 0.40 / 0.55, topic at most 48 h | 50 | 43 | **86%** (74-93%) |
| `app_pairs.xlsx`, the app's own topics (0.40, 48 h), articles after the trial | 49 (1 `u`) | 45 | **92%** (81-97%) |
| `embedding_pairs.xlsx`, vietnamese-sbert, join 0.55, 48 h | 50 | 37 | **74%** (60-84%) |
| `embedding_pairs.xlsx`, vietnamese-sbert, join 0.65, 48 h | 50 | 43 | **86%** (74-93%) |
| `common_pairs.xlsx`, DBSCAN eps 0.5 | 50 | 27 | **54%** (40-67%) |
| `common_pairs.xlsx`, KMeans size 8 | 50 | 8 | **16%** (8-29%) |

**Second rater (11 December 2026).** A second person labelled the same 100 `stricter_pairs` without seeing the first rater's answers (`stricter_pairs_rater2.xlsx`). Agreement was low: 54 of 99 pairs, Cohen's kappa 0.18. They found 46% (36 h) and 34% (0.40) of the pairs to be one event. Nearly all the difference is one way: 45 pairs the first rater called `1` the second called `0`, mostly different developments of one story (for example the Hanoi gas explosion, the US tariff on Vietnam), which the rule above counts as `1`. The second rater probably read "same event" as "same news item". The decision to use the first rater's labels was made by the team lead; the figures above are therefore one rater's and depend on this reading of "same event". The first rater's labels may also be generous on a few pairs (for example 73 and 97).

Pair 17 of `embedding_pairs` was also discussed with the AI assistant before it was labelled.

What was tried: a sweep of both cosine thresholds ([sweep_results.csv](sweep_results.csv), `sweep_thresholds.py`) and two time rules ([window_results.csv](window_results.csv), `try_time_window.py`). Closing a topic that goes quiet barely helps, because long stories publish every few hours; capping how long a topic can run does.

**Adopted on 9 December:** join 0.30, merge 0.55, a topic covers at most 48 hours. **Changed on 11 December:** join 0.40 (merge 0.55 and 48 hours unchanged, `backend/pipeline/clustering/pipeline.py`), because the team set a minimum of 75% and the first setting measured 68%. The database was regrouped each time; after the second regrouping the largest topic has 50 articles.

**Limits to state in the report**

- 68% against 49% is a difference near the edge of significance (p about 0.055), on 50 pairs, and the setting was chosen after looking at several.
- About a third of same-topic pairs are still different events.
- Recall was only measured on pairs sampled from the old grouping, so it is not reliable.
- A story longer than 48 hours becomes several topics. Growth for the 7-day range is mostly "Chưa đủ dữ liệu", because no topic lives long enough to have a previous week.
- The error rate the team accepts (P4-4) has not been set.

## Checking keywords (P3)

Which keyword method names an article best? Written before any labelling (14 December 2026). TextRank and the KeyBERT-style method were added the same day, still before any labelling.

`keywords.xlsx` (made by `python -m backend.experiments.make_keyword_sheet`) holds 50 random trial articles. Under each are the top 5 keywords of nine methods, merged and shuffled. Label every keyword in column `label`. Do **not** open `keywords_key.csv` until you have finished.

The question for each row: **does this keyword help a reader see what the article is about?**

| Label | Meaning |
|---|---|
| `1` | Yes: a name, place, event, object or action that is central to the article ("world cup", "giá vàng", "thuế") |
| `0` | No: a generic word ("tiếp", "thứ", "có thể"), a piece that means nothing alone ("nam tạm", "sung mỹ"), or something beside the point |
| `u` | Cannot tell |

Judge each keyword on its own, also when a similar one is in the same block ("thuế" and "thuế bổ sung" can both be `1`). The measure is precision@5 per method: the share of its keywords labelled `1`.

**Labelled on 20 December 2026** (rater 1; results in [NLP_HANDOVER.md](../NLP_HANDOVER.md#keywords-checked-by-hand-20-december)). 524 keywords are `1`, 523 `0`, none `u` (row 341 was blank in the file sent back and the rater then gave it `0`). A multi-word keyword counts as `1` when its words are whole, it reads as naming something, and that is central to the article. Before labelling, the rater asked the AI assistant about six keywords of article 1 ("cup kịch", "mấy tốp", "hạng", "việt nam", "world cup", "thứ") and about "mỹ việt nam" of article 2, and was told how it would label them.

## Rating trend rankings (P5-7)

Does the trend score pick better topics than counting articles? Written before any rating (12 December 2026).

`trend_rating.xlsx` (made by `python -m backend.experiments.make_trend_rating`) holds, for five evenings (20:00), the top 10 topics of the score and the top 10 by article count alone, merged and shuffled. The rater sees the evening and up to two recent article titles of each topic, and not the method, score or counts. Do **not** open `trend_rating_key.csv` until you have finished.

The question for each row: **would you put this on a "trending now" list that evening?**

| Label | Meaning |
|---|---|
| `1` | Yes: an event or development that is new or heating up that day and that readers would care about |
| `0` | No: news that repeats every day whatever happens (gold price, weather, fixtures, lottery), a minor or promotional item, or two titles that are not about one thing |
| `u` | Cannot tell from the titles |

The measure is precision@10 per method: the share of its top 10 labelled `1`, averaged over the five evenings.

### Results (14 December 2026)

Two raters, 70 rows each: `trend_rating_rater1.xlsx` and `trend_rating_rater2.xlsx`. Rater 1 asked the AI assistant about the auction rule and item 55 while rating.

| precision@10 | Trend score | Article count only |
|---|---|---|
| Rater 1 | 0.78 (39/50) | 0.72 (36/50) |
| Rater 2 | 0.68 (34/50) | 0.50 (25/50) |
| Both said `1` | 0.62 (31/50) | 0.46 (23/50) |

- The score is ahead for both raters. For rater 2 it is at least as good on all five evenings; for rater 1 it is better on three, equal on one and worse on one.
- The raters agree on 49 of the 68 rows both labelled `0` or `1` (72%), Cohen's kappa 0.37 (fair). 17 of the 19 other rows are `1` for rater 1 and `0` for rater 2, so rater 2 was stricter.
- Looking only at the topics that one method picked and the other did not (20 each; this split was chosen after rating): labelled `1` by the score's against the count's: rater 1 19 and 16 (Fisher p = 0.34), rater 2 16 and 7 (p = 0.01).
- Limits: two raters, five evenings, and the rows are not independent, so the p values are only a guide. The result compares the two rankings; it does not show that the weights of the score are the best ones.


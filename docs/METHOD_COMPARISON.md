# Methods to compare

Which method each research role uses as its main one, and which others are compared against it. **This is a proposal, not an agreed decision**: the team confirms or changes it in the sync meeting. Task IDs are from [TASKS.md](TASKS.md).

## How to read it

| Label | Meaning |
|---|---|
| **Main** | Built first. It gives the next role its input, so the chain does not wait. |
| **Compare** | Must be in the comparison table of the report. |
| **Optional** | Only if time is left. |

Rules for the comparison:

1. Every step below must exist in the pipeline. What is compared is *how* the step is done, not whether it is done. Basic cleaning is the only fixed step.
2. Change **one step at a time** and keep every other step on its Main method. Then a change in the result can be traced to that step. Do not try every combination.
3. Fix the scoring method **before** running the methods: the same manually labelled sample for every method, and the criteria written down first.
4. Whatever method is chosen, the output keeps the same shape (for example the `article_keywords` table), so changing a method later does not break the next role.
5. "Better" is judged on quality, speed and weight (GPU, large libraries), and how easily it can be explained at the defense. A method that is only slightly better but much heavier does not have to win. Keeping the Main method with numbers behind it is a valid result.
6. Set a deadline for choosing (end of W5), so the comparison does not run into the feature freeze on 27 December.

The Main method is a **baseline**, not a claim that it is the best. TF-IDF is simple, fast and explainable, but on short text (title + RSS description) it can miss two articles about the same event that use different words. That is why embeddings are compared.

## Giang: Vietnamese NLP (P3-2, P3-3, P3-5)

Input is title + RSS description. Output goes into `article_keywords`.

| Step | Main | Compare | Optional |
|---|---|---|---|
| 1. Cleaning (almost fixed) | Lowercase, remove HTML and URLs, Unicode NFC | Keep or drop numbers (for example "5%", "2026") | Cut repeated source text such as "(VnExpress)" |
| 2. Word segmentation | underthesea | No segmentation (syllables) · pyvi · syllable bigrams | VnCoreNLP · PhoBERT tokenizer |
| 3. Stopwords | List of Vietnamese stopwords | No removal · own news stopword list · remove words found in too many articles | Part-of-speech filter |
| 4. Keywords per article | TF-IDF | TF-IDF with bigrams · plain term frequency · YAKE | TextRank · RAKE · BM25 · KeyBERT · named entities |
| 5. Cluster labels (after Vinh's clusters exist) | Top TF-IDF terms of the cluster | c-TF-IDF · terms found in the most articles of the cluster · title of the article nearest the cluster centre | 2–3 top keywords joined · named entities of the cluster |

How to measure:

- Keywords: Precision@5 on about 100 manually checked articles, share of overly generic keywords (the P3-5 check), processing time.
- Cluster labels: two people rate each label 1–3 for "does it name the event".

## Vinh: topic detection (P4-2 to P4-7)

Input is Giang's keywords or text. Output is `topics` and `topic_articles`, with a stable `topic_id`.

| Step | Main | Compare | Optional |
|---|---|---|---|
| 1. Article representation | TF-IDF | TF-IDF with bigrams · multilingual embedding (Vietnamese-SBERT, jina, LaBSE) | TF-IDF and embedding together |
| 2. Clustering algorithm | Single-pass (a new article joins the nearest cluster if cosine is above a threshold) | Agglomerative · HDBSCAN (`leaf` and `eom`) | DBSCAN · KMeans (needs K, a weak baseline) |
| 3. Time window | Cluster the whole set | Sliding window (for example 48 hours) | — |
| 4. Keeping `topic_id` | Compare the new cluster centroid with the old topic centroids (cosine threshold) | Overlap of shared articles (Jaccard) | Optimal matching (Hungarian) |
| 5. Representative article | Nearest to the cluster centre | — | Earliest article · article covered by the most sources |

How to measure:

- About 300 labelled article pairs ("same event" or "different event"): pairwise precision, recall and F1, or B-cubed.
- Share of wrongly merged and wrongly split clusters (P4-6), share of one-article clusters, number of clusters.
- ID stability: run twice in a row and count how many topics keep their `topic_id`.
- Sweep the cosine threshold (for example 0.5 to 0.9); the threshold is the most important parameter.

Steps 2 and 4 matter most, so compare them first.

## Tuệ Anh: trend analysis (P5-3 to P5-7)

Input is the topics and their articles. Count by `published_at`, not `first_seen_at`: articles read after a collector stop all get the restart time as `first_seen_at`. Output is `topic_scores` (0–100 over the latest 24 hours, status rising, new, stable or falling).

| Step | Main | Compare | Optional |
|---|---|---|---|
| 1. Counting | Articles in the last 24 hours | Hourly counts with a moving average | — |
| 2. Growth | Ratio against the previous period (6 hours against the same hours the day before) | Smoothed ratio (add a constant) · absolute difference | Acceleration |
| 3. Score formula | Weighted sum, scaled 0–100 (growth, article count, number of sources, novelty) | Article count only (the P5-7 baseline) · z-score against the topic's own history | Kleinberg burst detection |
| 4. Adjustments | Minimum baseline count (`MIN_BASELINE`, P5-2) | Time decay | — |
| 5. Status | Threshold rules | — | — |

How to measure:

- Precision@10: manual rating of "is this topic really emerging" for each method's top 10, with raters who do not know which method ranked it.
- Detection delay: hours from the first article of an event to the first `rising` flag.
- Spearman correlation between the rankings, to see whether the methods really differ.
- Ablation: remove one part of the formula at a time and see how much quality drops.
- Thể thao as a control: steady daily coverage should not rank high just because it has many articles.

Limit to state in the report: the original data covers about 7 days, so 7-day growth cannot be tested on it (it needs 14 days).

## Shared labelled data

- Take one fixed sample from the 4,833 trial articles (first seen before 28 Nov 2026 08:47 UTC) and use that file, not the live database, for every comparison.
- Split by day: for example 21–25 Nov to tune parameters and 26–28 Nov for the final measurement. Articles collected from 29 Nov are extra held-out data and for the full-flow test and the demo.
- Two people rate part of the sample, and the agreement is reported (Cohen's kappa), so the labels can be trusted.
- Order of dependency: Giang → Vinh → Tuệ Anh. If Giang is not ready, Vinh and Tuệ Anh start from a simple baseline.

## Ideas from similar projects

| Source | What to take |
|---|---|
| [vuminhhoa.com news trend tracker](https://vuminhhoa.com/en/blog/vietnamese-news-trend-tracker) (personal blog, Oct 2026) | Match new clusters to old topics by centroid; set the merge threshold higher than the join threshold; HDBSCAN `leaf` keeps events apart; weight the number of distinct sources in the score; log the reason for every status change. The author has no labelled evaluation set and says the thresholds are guesses, which is the gap this project can fill. |
| [Vietnamese-News-Topic-Modeling](https://github.com/maithanhphuc2004/Vietnamese-News-Topic-Modeling) (HUTECH student project, 2025) | A comparison table of several methods with several metrics; content-based duplicate removal (MinHash + LSH); dropping very short documents. It is static topic modelling on long articles from one source, so its numbers (NMF best) should not be copied to this project. |

# Vietnamese NLP: handover (P3-7)

What the NLP step does, how to run it again, and where it is weak. Code is in `backend/pipeline/nlp/`. Main method only: the comparison methods in [METHOD_COMPARISON.md](METHOD_COMPARISON.md) are not built.

## What goes in and out

| | |
|---|---|
| Input | `articles.title` and `articles.description` (the RSS description) |
| Output 1 | `article_keywords(article_id, keyword)`: 5 keywords per article, shown with spaces ("giá vàng") |
| Output 2 | `topics.keywords`: the 3 labels of each topic, written by the clustering step with `nlp/labels.py` |

Steps of the main method:

| Step | File | What it does |
|---|---|---|
| 1. Cleaning | `cleaning.py` | Lowercase, remove HTML and URLs, Unicode NFC |
| 2. Word segmentation | `tokenizer.py` | underthesea |
| 3. Stopwords | `stopwords.py`, `data/stopwords_vi.txt` | Remove words in the list; drop single characters, numbers and punctuation |
| 4. Keywords | `keywords.py` | TF-IDF over all articles; the title counts 3 times |
| 5. Cluster labels | `labels.py` | Each topic is one document; its top 3 TF-IDF terms are the label |

Example (article 1330, real data):

```
title:       FIFA công bố danh sách U17 Việt Nam dự World Cup 2026
description: (Dân trí) - Theo FIFA, đội tuyển U17 Việt Nam đã chốt danh sách 21 cầu thủ ...
tokens:      fifa công_bố danh_sách u17 việt_nam dự_world cup ...
keywords:    cup | danh sách | dự world | fifa | u17
topic label: u17 | cup | fifa            (topic 1353, 3 articles, 9 Dec 2026)
```

## Run it again

Use Python 3.12 (underthesea has no install for 3.14). From the repo root:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt underthesea scikit-learn
alembic -c backend\alembic.ini upgrade head
python -m backend.app.seed                                   # needed first: the sources must exist
python -m backend.app.import_collector <copy of the collector .sqlite3>
python -m backend.pipeline.nlp.pipeline --db                 # article_keywords
python -m backend.pipeline.clustering.pipeline --db          # topics, topic_articles, topic labels
```

`python -m backend.pipeline.run --collector-db <collector .sqlite3>` does the import (through its own copy), keywords, clustering and scoring in one command.

- Copy the collector file before importing: the collector writes to it all the time.
- The keyword step rewrites every row, so it can be run any number of times (about 30 seconds for 10,279 articles). IDF is computed over all articles, so always run it on the whole set, not on one article.
- Without a database: `python -m backend.pipeline.nlp.pipeline --csv in.csv --out keywords.csv` (a `title` column is enough).
- Tests: `pytest backend/pipeline`.

## How it did

- On 9 Dec 2026 (10,279 articles): 51,395 keyword rows, 5 for every article; 9,800 different keywords. The most frequent are u17, giá, vàng, đại hội, thuế, ukraine, iran.
- P3-5 check on 5 Dec (8,670 articles), done by listing the most frequent keywords: most are real topics (u17, giá, vàng, jensen). Seven generic words (gần, con, cao, mức, lượng, trở lại, ba) and the number words (hai, bốn, …) were top keywords of 30–45 articles in unrelated topics, and are now stopwords. 12 other words that are broad but can still name a topic (tăng, giảm, mua, nhà, cấm, thế giới, việt nam, trung tâm, kỷ lục, đề xuất, dự án, giá) are 1.8% of the rows; they were kept on purpose, because "giá" is a good keyword in "giá vàng".
- **Not measured:** Precision@5 on a hand-checked sample. The list above is a check by eye, not a score.

## Known weak points

1. **Word segmentation splits or glues names.** "mã độc" became "mã" + "độc"; "dự World Cup" became "dự_world" + "cup"; "Man Utd" became "man" + "utd"; "New Zealand" became "new" + "zealand"; "Long Thành" became "long". This is the largest defect, and the reason to compare pyvi, syllable bigrams or a proper-noun list (METHOD_COMPARISON, Giang step 2).
2. **One thing, several spellings:** "tphcm", "tp.hcm" and "hcm" are three keywords. A cleaning rule would fix it.
3. **Short text.** Title + description is 1–3 sentences; two articles on one event can share no keyword. This is why topics are built from the TF-IDF vectors of the whole text and not only from the 5 keywords.
4. **The stopword list is hand-made** (the file has a comment for each group). Check new generic words by listing the top keywords again.

## Method comparison: pre-screen (14 December 2026)

`python -m backend.experiments.compare_nlp` (needs `pip install pyvi==0.1.1 yake==0.7.3`, and torch with sentence-transformers for the KeyBERT-style method) changes one step at a time on the 4,833 trial articles ([labels/compare_nlp_results.csv](labels/compare_nlp_results.csv)). Precision and recall are those of single-pass clustering on the variant's tokens, measured on 839 labelled pairs. The pairs were drawn from groupings built on underthesea tokens, so they favour the main method. A fixed join threshold means something different for each variant, so compare rows with about the same precision.

| Variant | Join | Precision | Recall | Preprocessing |
|---|---|---|---|---|
| **main (underthesea, stopword list, numbers dropped)** | 0.40 | 0.90 | 0.51 | 7-14 s |
| pyvi | 0.40 | 0.90 | 0.52 | 3.5 s |
| no segmentation (syllables) | 0.45 | 0.89 | 0.51 | 0.3 s |
| syllables and syllable pairs | 0.40 | 0.91 | 0.40 | 0.6 s |
| no stopword removal | 0.40 | 0.91 | 0.49 | 13 s |
| drop words in more than 5% of articles, no list | 0.40 | 0.93 | 0.47 | 10 s |
| numbers kept | 0.40 | 0.89 | 0.49 | 7 s |

- **For clustering the steps matter little.** pyvi, and no segmentation at all, give the same result as underthesea at about the same precision; without segmentation the step is far faster. Times are from one machine while it was also collecting, so only their rough ratio counts. Stopwords and numbers change the figures by a few points at most.
- **For keywords they matter** (measured by hand below). Syllables make shorter, broader keywords (35% are in more than 2% of the articles, against 21% for the main method, and 38% for plain term frequency). YAKE gives mostly long phrases (9% common) that barely overlap with the main method's (0.07). TextRank (38% common) is close to plain term frequency (overlap 0.62 with the main method); the KeyBERT-style ranking, which orders the article's own words by the closeness of their `vietnamese-sbert` embedding to the article's, is as generic as the main method (22%) but picks different words (0.27) and takes about 450 s against seconds. It is a reimplementation of the KeyBERT idea, not the `keybert` package. This share is only a stand-in: longer phrases are rarer by nature. The hand check is below.
- Not tried: VnCoreNLP, an own news stopword list, cluster-label methods.

### Keywords checked by hand (20 December)

Rater 1 labelled the 1,047 keywords of `labels/keywords.xlsx` without knowing which method chose them (50 random trial articles, top 5 of nine methods). Precision@5 is the share of a method's keywords that help a reader see what the article is about. The intervals are 95% bootstrap intervals over articles (10,000 draws), because the keywords of one article are not independent; "difference" is paired, against the method in use.

| Method | Precision@5 | 95% CI | Difference |
|---|---|---|---|
| KeyBERT-style | 72% (181 of 250) | 66-78% | +6 points (0 to +12) |
| TF-IDF with pairs | 68% (169 of 250) | 62-73% | +2 (-4 to +8) |
| plain term frequency | 66% (166 of 250) | 61-72% | 0 (-4 to +5) |
| TextRank | 66% (166 of 250) | 61-71% | 0 (-4 to +4) |
| **underthesea TF-IDF (in use)** | **66%** (165 of 250) | 60-72% | |
| pyvi | 65% (163 of 250) | 58-72% | -1 (-5 to +3) |
| YAKE | 58% (145 of 250) | 53-64% | -8 (-16 to 0) |
| syllables and syllable pairs | 44% (110 of 250) | 38-51% | -22 (-30 to -14) |
| no segmentation (syllables) | 34% (86 of 250) | 27-42% | -32 (-39 to -24) |

- **Word segmentation is what matters.** Without it precision falls by 22 to 32 points, although clustering did not get worse (see the table above). underthesea and pyvi are level.
- **The KeyBERT-style ranking scores highest**, but its advantage is only just above zero, with eight methods compared against one and one rater. It takes about 450 s against seconds and needs torch, so the app keeps TF-IDF.
- Plain term frequency and TextRank are level with TF-IDF, so IDF adds little to a list of five keywords per article here.
- Limits: one rater; a few keywords were discussed with the AI assistant first ([labels/README.md](labels/README.md#checking-keywords-p3)); joined phrases count when their words are whole, which is lenient to the methods that build phrases.

## Full text: not collected (P3-6)

Decided on 9 December 2026 by the team lead: the project uses title and RSS description only, and full text is a direction for later work.

- **For:** descriptions are short (133 to 218 characters on average), so two articles on one event can share few words; full text could improve keywords and reduce wrongly split events.
- **Against:** each of the four sources' terms and `robots.txt` would have to be checked; it needs an extractor per site and several hundred page downloads a day before the freeze on 27 December; the clustering thresholds were chosen on short text and would need new labels; old articles have no body.
- The largest clustering error measured is long stories chaining into one topic ([CLUSTERING_HANDOVER.md](CLUSTERING_HANDOVER.md)). Those articles already share their vocabulary, so more text is unlikely to separate them.

Not tested: no clustering was run on full text, and recall is not reliably known, which is where full text would help.

## Not done

An own news stopword list and c-TF-IDF labels; a second rater for the keywords.

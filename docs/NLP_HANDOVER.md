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
keywords:    u17 | cup | danh sách | fifa | việt nam
topic label: u17 | world | cup           (topic 23, 190 articles)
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

- Copy the collector file before importing: the collector writes to it all the time.
- The keyword step rewrites every row, so it can be run any number of times (about 30 seconds for 8,670 articles). IDF is computed over all articles, so always run it on the whole set, not on one article.
- Without a database: `python -m backend.pipeline.nlp.pipeline --csv in.csv --out keywords.csv` (a `title` column is enough).
- Tests: `pytest backend/pipeline`.

## How it did on 5 Dec 2026 (8,670 articles)

- 43,350 keyword rows, 5 for every article; 8,947 different keywords.
- P3-5 check, done by listing the most frequent keywords: most are real topics (u17, giá, vàng, jensen). Seven generic words (gần, con, cao, mức, lượng, trở lại, ba) and the number words (hai, bốn, …) were top keywords of 30–45 articles in unrelated topics, and are now stopwords. 12 other words that are broad but can still name a topic (tăng, giảm, mua, nhà, cấm, thế giới, việt nam, trung tâm, kỷ lục, đề xuất, dự án, giá) are 1.8% of the rows; they were kept on purpose, because "giá" is a good keyword in "giá vàng".
- **Not measured:** Precision@5 on a hand-checked sample. The list above is a check by eye, not a score.

## Known weak points

1. **Word segmentation splits or glues names.** "mã độc" became "mã" + "độc"; "dự World Cup" became "dự_world" + "cup"; "Man Utd" became "man" + "utd"; "New Zealand" became "new" + "zealand"; "Long Thành" became "long". This is the largest defect, and the reason to compare pyvi, syllable bigrams or a proper-noun list (METHOD_COMPARISON, Giang step 2).
2. **One thing, several spellings:** "tphcm", "tp.hcm" and "hcm" are three keywords. A cleaning rule would fix it.
3. **Short text.** Title + description is 1–3 sentences; two articles on one event can share no keyword. This is why topics are built from the TF-IDF vectors of the whole text and not only from the 5 keywords.
4. **The stopword list is hand-made** (the file has a comment for each group). Check new generic words by listing the top keywords again.

## Not done

Compare methods of every step (pyvi, YAKE, bigrams, own news stopword list, c-TF-IDF labels); Precision@5 on about 100 hand-checked articles; the decision on full text (P3-6), which waits for the hand-labelled pairs in [labels/](labels/README.md).

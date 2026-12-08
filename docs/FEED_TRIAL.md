# 7-day feed trial

Run the collector on all 20 RSS feeds (4 sources × 5 categories, see [README](../README.md)) for 7 consecutive days before the pipeline design is fixed. Seven days covers one full weekly cycle, including the weekend rise in sports coverage.

Owner: Thành (Data). Polling interval: every 15 minutes, as shown in the prototype.

## What to record

Per feed, per poll:

| Metric | Why |
|---|---|
| New articles | Daily volume per source and category; baseline for routine coverage |
| Duplicates within a source | Same article listed in two categories of one source — to be removed |
| Duplicates across sources | Same story republished by several sources — kept, it feeds the source-count signal |
| Feed read errors | Timeouts, HTTP errors, malformed XML — input for the System Status page and failure tests |
| Feed retention | Age of the oldest item in the feed — decides how often each feed must be polled |
| Description length | Length of each item's RSS description and the share of items with an empty one — decides whether full-text scraping is needed |

## Full-text decision

Collection starts with RSS only (title + description). After the trial, Vinh clusters the stored articles on title + description and checks wrongly merged and wrongly split events by hand. Full-text scraping is added — per source, for analysis only — if that source's descriptions are too short or empty, or if clustering errors are high.

**Decided on 9 December 2026: no full text** (P3-6). Clustering errors are still noticeable (about a third of same-topic pairs are different events), but the largest cause is not one that more text is likely to fix; the reasons are in [NLP_HANDOVER.md](NLP_HANDOVER.md).

## Rules

- **Store the articles, not only the counts.** The 7-day set becomes the shared sample dataset (Lead, milestone 2) and the "previous period" for growth calculations (Tuệ Anh).
- **Do not block other roles.** Giang, Vinh and Tuệ Anh start on the first day's data while the collector keeps running.
- **Feed retention does not need 7 days.** It can be read from the oldest item's date on the first poll.

## Already measured (16 November 2026)

| Source | Items per feed | Oldest item |
|---|---|---|
| Dân trí | 100 | 4–17 days old, depending on category |

## Measured on 21 November 2026

One poll of all 20 feeds (collector, single read; not the 7-day trial). Retention is the age in days of the oldest item in the feed. Tuổi Trẻ dates contain no time zone; interpreting them as Vietnam time (UTC+7) is an inference, not publisher metadata. The newest item was about 40 minutes older than the poll, which supports that interpretation. See [collector README](../collector/README.md).

| Source | Items per feed | Oldest item (days), by category |
|---|---|---|
| VnExpress | 60 | Thời sự 2.8 · Thế giới 2.1 · Kinh tế 3.1 · Công nghệ 4.2 · Thể thao 3.3 |
| Tuổi Trẻ | 50 | Thời sự 0.9 · Thế giới 1.1 · Kinh tế 1.1 · Công nghệ (Nhịp sống số) 52.2 · Thể thao 1.3 |
| Thanh Niên | 50 | Thời sự 0.9 · Thế giới 2.2 · Kinh tế 1.9 · Công nghệ 4.1 · Thể thao 1.7 |
| Dân trí | 100 | Thời sự 1.9 · Thế giới 3.8 · Kinh tế 3.2 · Công nghệ 16.8 · Thể thao 6.6 |

Several feeds hold less than one to two days of items, so 15-minute polling is needed to avoid gaps. The Dân trí row above (4–17 days) was measured on 16 November; the 21 November values for the same source are in this table.

## Retention from stored trial polls (24 November 2026)

The table below is from `python -m collector --trial-summary` on the local collector database. It summarizes 229 recorded polls per feed through 24 November 2026 06:19 (+07:00). Retention is the maximum recorded `retention_seconds` per feed, converted to days and rounded to one decimal; it is not a single-poll reading.

| Source | Oldest item (days), by category |
|---|---|
| VnExpress | Thời sự 3.7 · Thế giới 3.0 · Kinh tế 4.1 · Công nghệ 5.8 · Thể thao 3.6 |
| Tuổi Trẻ | Thời sự 1.7 · Thế giới 2.3 · Kinh tế 1.8 · Công nghệ (Nhịp sống số) 54.8 · Thể thao 1.8 |
| Thanh Niên | Thời sự 1.8 · Thế giới 3.0 · Kinh tế 3.2 · Công nghệ 5.7 · Thể thao 2.1 |
| Dân trí | Thời sự 2.9 · Thế giới 4.8 · Kinh tế 3.8 · Công nghệ 17.2 · Thể thao 6.7 |

## Results of the 7-day trial (21–28 November 2026)

Window: 21 November 15:47 to 28 November 15:47 (+07:00). Computed on 29 November from a copy of Thành's collector database, with the validation code at commit `e3afd96`. The database file is not in the repository.

- **Status: complete** for all 20 feeds: each has a successful poll on every one of 7 consecutive UTC calendar days.
- **Average coverage: 95.4%** (92.6% to 96.4% per feed). Coverage is the share of 15-minute intervals that hold a successful poll. Results from this data must state it; it does not show that no article was lost.
- **Polls:** 651 recorded per feed (672 intervals); 159 failed feed reads in total. A failed read did not stop the other feeds.
- **Longest gaps with no poll** (both on 22 November): 4 h 14 min (15:20 to 19:34) and 1 h 47 min (10:47 to 12:35).
- **Dân trí** had the most failures (25 to 27 per feed; 128 of their 129 failures were `URLError` timeouts), concentrated on 25 November between 10:56 and 18:56, when all 5 feeds failed together in 20 polls. The database does not show the cause.
- **Articles:** 4,833 first seen in the window: 1,285 on the first poll (already in the feeds) and 3,548 later.

| Feed | Source | Category | Coverage | Failed polls | New on first poll | New later | New per day | Duplicates within source | Cross-source candidates | Retention (days, max) | Description length (average characters) | Empty descriptions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | VnExpress | Thời sự | 96.4% | 1 | 60 | 124 | 17.7 | 0.0% | 0.0% | 4.1 | 155 | 0.0% |
| 2 | VnExpress | Thế giới | 96.4% | 1 | 60 | 178 | 25.4 | 0.0% | 0.0% | 3.4 | 135 | 0.0% |
| 3 | VnExpress | Kinh doanh | 96.4% | 1 | 60 | 140 | 20.0 | 0.0% | 0.0% | 4.1 | 142 | 0.0% |
| 4 | VnExpress | Khoa học - Công nghệ | 96.4% | 1 | 58 | 79 | 11.3 | 2.1% | 0.0% | 6.6 | 151 | 0.0% |
| 5 | VnExpress | Thể thao | 96.4% | 1 | 60 | 151 | 21.6 | 0.0% | 0.0% | 3.6 | 162 | 0.0% |
| 6 | Tuổi Trẻ | Thời sự | 96.3% | 2 | 50 | 382 | 54.6 | 0.0% | 0.0% | 1.7 | 180 | 0.0% |
| 7 | Tuổi Trẻ | Thế giới | 96.4% | 1 | 48 | 218 | 31.1 | 4.0% | 0.0% | 2.3 | 141 | 0.0% |
| 8 | Tuổi Trẻ | Kinh doanh | 96.4% | 1 | 40 | 271 | 38.7 | 21.2% | 0.0% | 1.8 | 186 | 0.0% |
| 9 | Tuổi Trẻ | Nhịp sống số | 96.4% | 1 | 49 | 7 | 1.0 | 0.7% | 0.0% | 55.2 | 153 | 0.0% |
| 10 | Tuổi Trẻ | Thể thao | 96.4% | 1 | 50 | 220 | 31.4 | 0.0% | 0.0% | 2.2 | 165 | 0.0% |
| 11 | Thanh Niên | Thời sự | 96.1% | 3 | 50 | 354 | 50.6 | 0.0% | 0.4% | 1.8 | 176 | 0.3% |
| 12 | Thanh Niên | Thế giới | 96.1% | 3 | 50 | 140 | 20.0 | 0.0% | 0.0% | 3.0 | 177 | 0.0% |
| 13 | Thanh Niên | Kinh tế | 95.5% | 7 | 50 | 142 | 20.3 | 0.0% | 1.0% | 3.2 | 218 | 0.0% |
| 14 | Thanh Niên | Công nghệ | 96.1% | 3 | 50 | 76 | 10.9 | 0.0% | 0.0% | 5.7 | 133 | 0.0% |
| 15 | Thanh Niên | Thể thao | 96.1% | 3 | 50 | 190 | 27.1 | 0.0% | 0.0% | 2.1 | 194 | 0.0% |
| 16 | Dân trí | Thời sự | 92.6% | 27 | 100 | 332 | 47.4 | 0.0% | 1.1% | 3.0 | 183 | 0.0% |
| 17 | Dân trí | Thế giới | 92.7% | 26 | 100 | 164 | 23.4 | 0.0% | 0.7% | 5.0 | 160 | 0.0% |
| 18 | Dân trí | Kinh doanh | 92.7% | 26 | 100 | 209 | 29.9 | 0.0% | 0.5% | 4.0 | 186 | 0.0% |
| 19 | Dân trí | Công nghệ | 92.9% | 25 | 100 | 31 | 4.4 | 0.0% | 0.0% | 18.0 | 186 | 0.0% |
| 20 | Dân trí | Thể thao | 92.9% | 25 | 100 | 140 | 20.0 | 0.0% | 0.0% | 6.7 | 180 | 0.0% |

Notes: a URL listed by several feeds in one poll counts as new for the first feed only. Both duplicate rates are shares of the article items parsed over all polls. The cross-source figure counts exact-title matches only, and the match is attributed to the later source in the feed list, so VnExpress, which is first, always shows 0%. Description figures use all RSS items over all polls.

### Per-feed summary (P2-5)

Added on 30 November by Hồng Anh, from a copy of the same database.

**New per day** in the table is "New later" divided by the 7 days of the window. The first poll is left out because it picks up everything already in the feeds. This counts articles first seen, not articles published. The `new_per_day` column of `--trial-summary` is not used here: it includes the first poll and divides by the number of UTC dates with a poll.

- **Volume:** 507 new articles per day across the 20 feeds. By publish date, the full days 22–27 November (Vietnam time) have 348 to 588 of the stored articles each. The lowest is 22 November, a Sunday, which also holds the two longest gaps; the data does not separate the two effects.
- **Busiest feeds:** the Thời sự feeds of Tuổi Trẻ (54.6 per day), Thanh Niên (50.6) and Dân trí (47.4).
- **Quietest feeds:** Tuổi Trẻ Nhịp sống số (1.0 per day, with items up to 55.2 days old) and Dân trí Công nghệ (4.4). The other two technology feeds have about 11.
- **Duplicates within a source:** highest in Tuổi Trẻ Kinh doanh (21.2%), then Tuổi Trẻ Thế giới (4.0%), VnExpress Khoa học - Công nghệ (2.1%) and Tuổi Trẻ Nhịp sống số (0.7%); 0.0% in the other 16 feeds.
- **Duplicates across sources:** at most 1.1% per feed. Only exact titles are matched, so this does not measure how often sources cover the same story.
- **Errors:** Dân trí 25 to 27 per feed, Thanh Niên 3 to 7, VnExpress and Tuổi Trẻ 1 to 2.
- **Descriptions:** 133 to 218 characters on average. Only Thanh Niên Thời sự has empty ones (0.3%). Length alone does not settle the full-text decision, which also depends on the clustering check.

## Shared sample articles (P2-6)

Exported on 30 November by Hồng Anh. Shared the same day through a private Drive folder, together with a copy of the 29 November database (4,848 articles, which includes 15 first seen after the window); Hồng Anh reports that a recipient could open it. The link is not stored in the repository.

| Item | Value |
|---|---|
| File | `sample-articles_2026-11-21_2026-11-28.csv` (not in the repository) |
| Columns | `source`, `url`, `title`, `publish_date` (UTC; UTF-8 with BOM) |
| Selection | Articles first seen before the window end, `2026-11-28T08:47:06.139155+00:00` |
| Rows | 4,833: Dân trí 1,376 · Tuổi Trẻ 1,335 · Thanh Niên 1,152 · VnExpress 970 |
| SHA-256 | `e7d39067f1771249307a8eeb56a3cd9ae9609a442adc4c1f1baa00956240b0e5` |

Checks: no empty values and no repeated source and URL pair; the same rows as the 7-day CSV that Thành sent; all 2,396 URLs of the [interim sample](samples/sample-articles_2026-11-24.csv) are included.

Some articles were published before the window started, so filter by `publish_date` for per-day figures. Tuổi Trẻ dates have no time zone and are read as Vietnam time (see above). The file has no description or category: experiments that need them must read the database.

**In the repository (P1-2).** The same 4,833 articles, now with `description`, `published_at` and `first_seen_at`, are in [`samples/sample-articles_2026-11-21_2026-11-28.csv`](samples/sample-articles_2026-11-21_2026-11-28.csv) (UTF-8, about 2.3 MB; per source: Dân trí 1,376 · Tuổi Trẻ 1,335 · Thanh Niên 1,152 · VnExpress 970, no repeated source and URL pair). It is the one shared dataset for the experiments; later collection does not change it. It is written from the PostgreSQL database by `python -m backend.experiments.export_trial_articles`, which selects `first_seen_at < 2026-11-28T08:47:06.139155+00:00` and stops if the count is not 4,833.

`--export-samples` writes every stored article. To rebuild the collector-format file, run the following from the repository root, with a **copy** of Thành's database at `<folder>/collector.sqlite3`:

```python
from datetime import datetime
from collector.reports import export_sample_articles
from collector.storage import SQLiteStore

end = datetime.fromisoformat("2026-11-28T08:47:06.139155+00:00")
articles = SQLiteStore("<folder>/collector.sqlite3").get_articles()
export_sample_articles(
    [a for a in articles if datetime.fromisoformat(a.first_seen_at) < end],
    "sample-articles_2026-11-21_2026-11-28.csv",
)
```

## Output

A short summary per feed: average new articles per day, duplicate rate (both kinds), error count, and retention — plus the stored article set.

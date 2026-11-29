# 7-day feed trial

Run the collector on all 20 RSS feeds (4 sources × 5 categories, see [README](../README.md)) for 7 consecutive days before the pipeline design is fixed. Seven days covers one full weekly cycle, including the weekend rise in sports coverage.

Owner: Person 2 (Data). Polling interval: every 15 minutes, as shown in the prototype.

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

Collection starts with RSS only (title + description). After the trial, Person 4 clusters the stored articles on title + description and checks wrongly merged and wrongly split events by hand. Full-text scraping is added — per source, for analysis only — if that source's descriptions are too short or empty, or if clustering errors are high.

## Rules

- **Store the articles, not only the counts.** The 7-day set becomes the shared sample dataset (Lead, milestone 2) and the "previous period" for growth calculations (Person 5).
- **Do not block other roles.** Persons 3, 4 and 5 start on the first day's data while the collector keeps running.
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

Window: 21 November 15:47 to 28 November 15:47 (+07:00). Computed on 29 November from a copy of Person 2's collector database, with the validation code at commit `e3afd96`. The database file is not in the repository.

- **Status: complete** for all 20 feeds: each has a successful poll on every one of 7 consecutive UTC calendar days.
- **Average coverage: 95.4%** (92.6% to 96.4% per feed). Coverage is the share of 15-minute intervals that hold a successful poll. Results from this data must state it; it does not show that no article was lost.
- **Polls:** 651 recorded per feed (672 intervals); 159 failed feed reads in total. A failed read did not stop the other feeds.
- **Longest gaps with no poll** (both on 22 November): 4 h 14 min (15:20 to 19:34) and 1 h 47 min (10:47 to 12:35).
- **Dân trí** had the most failures (25 to 27 per feed; 128 of their 129 failures were `URLError` timeouts), concentrated on 25 November between 10:56 and 18:56, when all 5 feeds failed together in 20 polls. The database does not show the cause.
- **Articles:** 4,833 first seen in the window: 1,285 on the first poll (already in the feeds) and 3,548 later.

| Feed | Source | Category | Coverage | Failed polls | New on first poll | New later | Duplicates within source | Cross-source candidates | Retention (days, max) | Description length (average characters) | Empty descriptions |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | VnExpress | Thời sự | 96.4% | 1 | 60 | 124 | 0.0% | 0.0% | 4.1 | 155 | 0.0% |
| 2 | VnExpress | Thế giới | 96.4% | 1 | 60 | 178 | 0.0% | 0.0% | 3.4 | 135 | 0.0% |
| 3 | VnExpress | Kinh doanh | 96.4% | 1 | 60 | 140 | 0.0% | 0.0% | 4.1 | 142 | 0.0% |
| 4 | VnExpress | Khoa học - Công nghệ | 96.4% | 1 | 58 | 79 | 2.1% | 0.0% | 6.6 | 151 | 0.0% |
| 5 | VnExpress | Thể thao | 96.4% | 1 | 60 | 151 | 0.0% | 0.0% | 3.6 | 162 | 0.0% |
| 6 | Tuổi Trẻ | Thời sự | 96.3% | 2 | 50 | 382 | 0.0% | 0.0% | 1.7 | 180 | 0.0% |
| 7 | Tuổi Trẻ | Thế giới | 96.4% | 1 | 48 | 218 | 4.0% | 0.0% | 2.3 | 141 | 0.0% |
| 8 | Tuổi Trẻ | Kinh doanh | 96.4% | 1 | 40 | 271 | 21.2% | 0.0% | 1.8 | 186 | 0.0% |
| 9 | Tuổi Trẻ | Nhịp sống số | 96.4% | 1 | 49 | 7 | 0.7% | 0.0% | 55.2 | 153 | 0.0% |
| 10 | Tuổi Trẻ | Thể thao | 96.4% | 1 | 50 | 220 | 0.0% | 0.0% | 2.2 | 165 | 0.0% |
| 11 | Thanh Niên | Thời sự | 96.1% | 3 | 50 | 354 | 0.0% | 0.4% | 1.8 | 176 | 0.3% |
| 12 | Thanh Niên | Thế giới | 96.1% | 3 | 50 | 140 | 0.0% | 0.0% | 3.0 | 177 | 0.0% |
| 13 | Thanh Niên | Kinh tế | 95.5% | 7 | 50 | 142 | 0.0% | 1.0% | 3.2 | 218 | 0.0% |
| 14 | Thanh Niên | Công nghệ | 96.1% | 3 | 50 | 76 | 0.0% | 0.0% | 5.7 | 133 | 0.0% |
| 15 | Thanh Niên | Thể thao | 96.1% | 3 | 50 | 190 | 0.0% | 0.0% | 2.1 | 194 | 0.0% |
| 16 | Dân trí | Thời sự | 92.6% | 27 | 100 | 332 | 0.0% | 1.1% | 3.0 | 183 | 0.0% |
| 17 | Dân trí | Thế giới | 92.7% | 26 | 100 | 164 | 0.0% | 0.7% | 5.0 | 160 | 0.0% |
| 18 | Dân trí | Kinh doanh | 92.7% | 26 | 100 | 209 | 0.0% | 0.5% | 4.0 | 186 | 0.0% |
| 19 | Dân trí | Công nghệ | 92.9% | 25 | 100 | 31 | 0.0% | 0.0% | 18.0 | 186 | 0.0% |
| 20 | Dân trí | Thể thao | 92.9% | 25 | 100 | 140 | 0.0% | 0.0% | 6.7 | 180 | 0.0% |

Notes: a URL listed by several feeds in one poll counts as new for the first feed only. Both duplicate rates are shares of the article items parsed over all polls. The cross-source figure counts exact-title matches only, and the match is attributed to the later source in the feed list, so VnExpress, which is first, always shows 0%. Description figures use all RSS items over all polls.

## Output

A short summary per feed: average new articles per day, duplicate rate (both kinds), error count, and retention — plus the stored article set.

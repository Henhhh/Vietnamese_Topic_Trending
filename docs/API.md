# REST API

Base path `/api`. Read-only. Run it with `uvicorn backend.app.main:app` (see [backend/README.md](../backend/README.md)); interactive docs are served at `/docs`. The JSON shapes are those in [api-samples](api-samples/README.md); a backend test checks that every field name matches the sample files.

## Common rules

- Times are ISO 8601 with the Vietnam offset, e.g. `2026-11-16T08:15:00+07:00`.
- `range`: `6h`, `24h` (default), `7d`. `source`: `vnexpress`, `tuoitre`, `thanhnien`, `dantri`.
- Everything counts back from `data_as_of`, the collection time of the latest finished run that has topic scores. While a newer run is in progress, the previous results stay visible.
- An error always has this body (other fields never appear):

```json
{"error": {"code": "topic_not_found", "message": "Không tìm thấy chủ đề"}}
```

| Status | `code` | When |
|---|---|---|
| 404 | `topic_not_found` | Unknown topic id, a non-numeric id (`/api/topics/abc`), or no finished run yet |
| 404 | `not_found` | Unknown URL |
| 422 | `invalid_parameter` | Bad `range`, `sort`, `source`, `limit` or `offset` (never silently replaced by a default) |

## `GET /api/topics` — Overview

| Parameter | Default | Notes |
|---|---|---|
| `range` | `24h` | |
| `source` | all | Counts only that source's articles; topics with none in the range disappear |
| `sort` | `score` | `score`, `articles`, `growth` (topics without growth go last) |
| `q` | — | Case- and diacritic-insensitive substring of the title or a keyword (`gia vang` finds "Giá vàng"; `%` and `_` are literal) |
| `limit` / `offset` | 10 / 0 | `limit` 1–50 |

Returns `data_as_of`, `range`, `summary` (`article_count` is all articles in the range, not only those in topics), `sources` (always all four), `total`, `limit`, `offset`, and `topics`. `rank` is the position in the filtered list, so page 2 with `limit=10` starts at 11.

Every topic with at least one article in the range is listed. A topic with no article in the latest 24 hours has no score in the published run: `score` and `status` are `null`, and under `sort=score` it comes after the scored topics, busiest first. The detail page returns `null` for both as well.

## `GET /api/topics/{topic_id}` — Topic Detail

Parameter: `range`. Returns `topic`, `timeline`, `representative_article` (may be `null`), `articles` (first 10, newest first; use the endpoint below for more), `related_keywords` (top 6 with counts) and `source_distribution` (all four sources, `0` where none).

- `timeline.bucket` is `1h` (6h), `2h` (24h) or `1d` (7d), giving 6, 12 or 7 points. Buckets start on round Vietnam clock times, so the last one is cut off at `data_as_of` and has `"complete": false`.
- `score` is one 24-hour score and does not change with `range`. `article_count`, `source_count`, `growth_pct`, the timeline, keywords and sources follow `range`.
- `growth_pct` compares with a baseline named in `growth_baseline`: `same_hours_yesterday` for `6h`, `previous_period` (the period of equal length just before) for `24h` and `7d`. It is `null` when the topic is `new` or the baseline has fewer than `MIN_BASELINE` articles (3 in `backend/app/config.py`; see [TRENDS_HANDOVER.md](TRENDS_HANDOVER.md)).
- A topic without a score in the published run (cooled down, or never scored) returns `status: null` and `score: null`.

## `GET /api/topics/{topic_id}/articles`

Parameters: `range`, `source`, `limit` (1–50, default 10), `offset`. Returns `{ total, limit, offset, items }`, newest first (ties by article id). `total` matches the `article_count` of the same range. `published_at` is the publish time, or the time the article was first seen when the feed gave none. `excerpt` is the feed description cut to 200 characters.

## `GET /api/keywords` — Keyword trends

Keywords (the 5 TF-IDF keywords of each article) by number of articles in the range, against the baseline period of the same range as for topics. A topic lasts at most 48 hours, so this is what shows a 7-day trend.

Query: `range` = `6h` | `24h` | `7d` (default `7d`), `source`, `sort` = `growth` (default) | `articles`, `limit` 1-50 (default 10). An unknown value gives 422.

Response: `data_as_of`, `range`, `total` (keywords listed) and `keywords`, each with `keyword`, `article_count`, `previous_count`, `source_count`, `growth_pct` and `sparkline` (one count per bucket, as in `/api/topics`). Only keywords with at least `KEYWORD_MIN_COUNT` articles (5) are listed. `growth_pct` is `null` when the previous period has fewer than `MIN_BASELINE` articles; with `sort=growth` those come last.

## `GET /api/status` — System Status

No parameters. Returns:

- `data_as_of`: start of the latest finished run.
- `summary` and `feeds`: one entry per feed (always 20). A feed's `status` and `new_article_count` come from the newest run that has a result for it; `last_fetched_at` is its last successful read, even from an older run. `no_data` means no run has covered it yet.
- `warnings`: feeds whose newest result is an error, with `last_success_at`.
- `latest_run` (any status, with the four `steps`; missing steps are `pending`), `last_completed_run` (`completed` or `partial`), and `recent_runs` (the 5 newest). All three are `null` or empty before the first run. A collector poll imported into the database (only the `collect` step, no error message) is left out of all three: the pipeline run that imported it repeats its counts. While no pipeline run has finished, every record is shown.

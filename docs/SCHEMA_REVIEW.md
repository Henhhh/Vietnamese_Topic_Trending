# Schema review (P6-2) — API contract and database v1

**Owner:** Hoàng · **Date:** 29 November 2026 · **Status:** v1 for the team to read; migrations (P6-3) follow this file.

Reviewed: [api-samples](api-samples/) (3 JSON files), [UI_STRUCTURE.md](UI_STRUCTURE.md), the collector schema ([storage.py](../collector/storage.py), [config.py](../collector/config.py)) and the interim CSV sample (24 Nov, 2,396 articles).

## 1. Result

**The JSON contract is confirmed as is.** The three samples are internally consistent (checked by script):

- Each topic's `sparkline` sums to its `article_count`; `timeline.points` and `source_distribution` sum to `article_count` (148); `articles.total` = 148.
- `status.json`: 20 feeds, 4 sources × 5 categories, `feeds_ok + feeds_error + feeds_no_data` = 20; the sum of feed `new_article_count` (178) equals `latest_run.new_article_count`.
- Open questions 1–3 were answered on 17–19 Nov (see the api-samples README) and are unchanged.

**Changes and additions** (the samples did not define these; the frontend only needs to know items 1–3):

| # | Gap | Decision |
|---|---|---|
| 1 | Error body not defined | Every error uses `{"error": {"code": "<code>", "message": "<text>"}}`. Unknown/merged/non-numeric `topic_id` → **404** `topic_not_found`. Invalid `range`, `source`, `sort`, `limit`, `offset` → **422** `invalid_parameter` (never silently fall back to a default). |
| 2 | `limit` / `offset` defaults | `limit` default **10**, max **50**; `offset` default 0, min 0. |
| 3 | Empty database (before the first completed run) | `data_as_of: null`, `topics: []`, `total: 0`, summary counts 0; `/api/status` returns `latest_run: null` and `last_completed_run: null`. Not an error. |
| 4 | `q` semantics | Case- and diacritic-insensitive substring match on topic title and keywords (`unaccent` + `ILIKE`). |
| 5 | `rank` | Not stored. It is the 1-based position in the filtered, sorted list and includes `offset` (page 2 starts at `offset + 1`). |
| 6 | `growth_pct` / `score` types | `score`: integer 0–100 (stored as `numeric(5,2)`, rounded in the API). `growth_pct`: integer, may be negative, `null` when new or below the minimum baseline (set by Tuệ Anh). |
| 7 | Time zone | Stored as `timestamptz` (UTC). The API returns ISO 8601 with `+07:00`. The CSV sample is in UTC (`+00:00`); the import must not strip the offset. |
| 8 | Missing `published_at` | The collector allows it (it has tests for missing dates). Counting and buckets use `effective_at = COALESCE(published_at, first_seen_at)`; the stored `published_at` stays null. |

## 2. Dependencies on other roles (found during the review)

| Role | What the backend needs | Why |
|---|---|---|
| Giang (NLP) | Keywords **per article**, not only per topic. | UI decision 2: "Từ khóa liên quan" follows the selected range, so counts must be computed over the articles in that range. Without per-article keywords the counts cannot change with `range`. |
| Vinh (Topics) | Write `topic_articles` (one topic per article) and keep `topic_id`. IDs come from the `topics` table and are never reused. | URL scheme `/topics/<id>`. |
| Tuệ Anh (Trends) | Write one `topic_scores` row per topic per run: `score`, `status`, and the minimum-baseline rule. | One 24-hour score; `growth_pct` is computed by the API from counts. |
| Thành (Data) | Feed IDs 1–20 in `collector/config.py` are the `feeds.feed_id` values. Poll results map to `runs` / `feed_run_results` (section 4). | `status.json` uses `feed_id`. |

## 3. Database v1 (PostgreSQL)

Scale check (updated 9 December 2026): the 7-day trial gave 4,833 articles, around 690 per day, and the database held about 10,300 after 18 days. Plain indexes are enough. The hourly table exists to meet Hoàng's task ("article counts per hour") and to give stable growth baselines, not because queries would be slow.

```sql
CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE TABLE sources (
  code text PRIMARY KEY,            -- vnexpress, tuoitre, thanhnien, dantri
  name text NOT NULL
);
CREATE TABLE categories (
  code text PRIMARY KEY,            -- thoi-su, the-gioi, kinh-te, cong-nghe, the-thao
  name text NOT NULL
);
CREATE TABLE feeds (
  feed_id integer PRIMARY KEY,      -- 1..20, same as collector/config.py
  source_code text NOT NULL REFERENCES sources(code),
  category_code text NOT NULL REFERENCES categories(code),
  rss_url text NOT NULL UNIQUE,
  UNIQUE (source_code, category_code)
);

CREATE TABLE articles (
  article_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_code text NOT NULL REFERENCES sources(code),
  url text NOT NULL,                -- normalized; dedup key together with source
  title text NOT NULL,
  description text NOT NULL DEFAULT '',   -- plain text, may be empty
  published_at timestamptz,         -- nullable, see decision 8
  first_seen_at timestamptz NOT NULL,
  last_seen_at timestamptz NOT NULL,
  effective_at timestamptz GENERATED ALWAYS AS (COALESCE(published_at, first_seen_at)) STORED,
  UNIQUE (source_code, url)
);
CREATE INDEX ix_articles_effective ON articles (effective_at DESC, article_id DESC);

CREATE TABLE article_feeds (        -- an article can appear in several feeds/categories
  article_id bigint NOT NULL REFERENCES articles ON DELETE CASCADE,
  feed_id integer NOT NULL REFERENCES feeds,
  PRIMARY KEY (article_id, feed_id)
);
CREATE TABLE article_keywords (     -- written by Giang
  article_id bigint NOT NULL REFERENCES articles ON DELETE CASCADE,
  keyword text NOT NULL,
  PRIMARY KEY (article_id, keyword)
);

CREATE TABLE runs (
  run_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  started_at timestamptz NOT NULL,
  finished_at timestamptz,          -- null while running
  status text NOT NULL CHECK (status IN ('running','completed','partial','failed')),
  data_as_of timestamptz,           -- collection time; set when the run completes
  new_article_count integer NOT NULL DEFAULT 0,
  duplicate_count integer NOT NULL DEFAULT 0,
  failed_feed_count integer NOT NULL DEFAULT 0,
  error_message text
);
CREATE TABLE run_steps (
  run_id integer NOT NULL REFERENCES runs ON DELETE CASCADE,
  step text NOT NULL CHECK (step IN ('collect','nlp','cluster','score')),
  status text NOT NULL CHECK (status IN ('completed','running','pending','failed')),
  started_at timestamptz,
  finished_at timestamptz,
  PRIMARY KEY (run_id, step)
);
CREATE TABLE feed_run_results (
  run_id integer NOT NULL REFERENCES runs ON DELETE CASCADE,
  feed_id integer NOT NULL REFERENCES feeds,
  status text NOT NULL CHECK (status IN ('ok','error')),
  fetched_at timestamptz,           -- set when the feed was read successfully
  new_article_count integer NOT NULL DEFAULT 0,
  error_message text,
  PRIMARY KEY (run_id, feed_id)
);

CREATE TABLE topics (
  topic_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,  -- never reused
  title text NOT NULL,
  keywords text[] NOT NULL DEFAULT '{}',    -- top 3, shown on the list
  representative_article_id bigint REFERENCES articles,
  first_seen_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
CREATE TABLE topic_articles (       -- one topic per article at a time
  article_id bigint PRIMARY KEY REFERENCES articles ON DELETE CASCADE,
  topic_id bigint NOT NULL REFERENCES topics
);
CREATE INDEX ix_topic_articles_topic ON topic_articles (topic_id);

CREATE TABLE topic_scores (         -- score history; the API reads the latest completed run
  topic_id bigint NOT NULL REFERENCES topics,
  run_id integer NOT NULL REFERENCES runs ON DELETE CASCADE,
  score numeric(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
  status text NOT NULL CHECK (status IN ('rising','new','stable','falling')),
  PRIMARY KEY (topic_id, run_id)
);
CREATE TABLE topic_hourly_counts (  -- filled each run; supports range + source + growth baseline
  topic_id bigint NOT NULL REFERENCES topics,
  hour_start timestamptz NOT NULL,  -- on a full hour, Vietnam time
  source_code text NOT NULL REFERENCES sources(code),
  article_count integer NOT NULL,
  PRIMARY KEY (topic_id, hour_start, source_code)
);
```

Notes:

- Rankings and Topic Detail read the latest run whose status is `completed` or `partial` and that has rows in `topic_scores`, so a collect-only run never empties the dashboard. A run still `running` is shown in `/api/status` only (UI decision 4).
- `topic_hourly_counts` is rebuilt by the clustering step on every run (P6-3), as a stored time series. The API does not read it: counts are taken from `topic_articles` joined to `articles`, which is fast enough at this size.
- `feeds.last_fetched_at` in the API = the latest `feed_run_results.fetched_at` of that feed where `status = 'ok'`.
- The summary's `feeds_ok` / `feeds_error` / `feeds_no_data` come from the latest completed run's `feed_run_results`; a feed with no row is `no_data`.
- `topics` that cool down are kept, so old links still open. A topic merged into another one is deleted from `topics` and returns 404 (as agreed).
- `source_distribution` and `sources` always list all 4 sources; the API fills missing sources with 0.

## 4. Mapping from the collector (SQLite) → PostgreSQL

| Collector | PostgreSQL | Note |
|---|---|---|
| `articles` (PK `source_code, url`) | `articles` | New `article_id`; keep the unique pair. |
| `articles.feed_ids_json` | `article_feeds` | Many-to-many. |
| `articles.category_codes_json` | via `article_feeds` → `feeds.category_code` | Not stored twice. |
| `polls` | `runs` | Collector writes `completed`, `partial`, `failed` (checked in `collector/service.py`): copied as they are. It never writes `running`. |
| `feed_poll_metrics` | `feed_run_results` | `error_count > 0` → `status = 'error'`. |

The CSV in `docs/samples/` has only `source, url, title, publish_date` (no description, no category), so it is good for a smoke test but the real import must read the collector's SQLite file.

## 5. Next (P6-3)

1. SQLAlchemy models and the first Alembic migration from section 3.
2. Seed script: `sources`, `categories`, the 20 `feeds`.
3. Import script from the collector's SQLite file.
4. Split P6-3 in the task sheet: (a) core tables, (b) hourly counts, (c) topic and score tables (the last depends on Vinh, Tuệ Anh).

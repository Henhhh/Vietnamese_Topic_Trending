# Backend (P6-3 to P6-5)

PostgreSQL schema v1 ([docs/SCHEMA_REVIEW.md](../docs/SCHEMA_REVIEW.md)), SQLAlchemy models, Alembic migration, the import from the collector, and the REST API the frontend reads.

All commands run **from the repository root**.

## Set up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
docker compose -f backend/docker-compose.yml up -d
```

The default `DATABASE_URL` is `postgresql+psycopg://topic:topic@localhost:5432/topic` (matches the compose file). Set the variable to use another database.

```bash
export PYTHONPATH=.
alembic -c backend/alembic.ini upgrade head     # creates the 13 tables and the unaccent extension
python -m backend.app.seed                      # 4 sources, 5 categories, 20 feeds
python -m backend.app.import_collector collector/data/<file>.sqlite3
```

Seed and import can be run again without creating duplicates.

## Run the processing pipeline

After the migration and the seed, one command imports the collector's articles and runs every step (about 40 seconds for 8,700 articles). It needs `pip install underthesea scikit-learn` on Python 3.12 or older:

```bash
python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3
```

To repeat it (a run every 15 minutes, the collector's own pace), keep this running in a terminal next to the collector: `python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3 --every 15`. Run one instance only. A failed run is printed and the loop goes on; Ctrl+C stops it and marks the run in progress as failed. A run takes about a minute for 8,700 articles and grows with the data. Closing the terminal or letting the PC sleep stops it, like the collector.

It reads a copy of the collector file, so the collector can keep running. Each run adds a `runs` row with the steps `collect`, `nlp`, `cluster`, `score`; the API shows it once it is `completed` (every feed read) or `partial` (some feed failed). If a step raises, the run is `failed` and the dashboard keeps the previous data. Without `--collector-db` it processes what is already in the database. Single steps: `python -m backend.pipeline.nlp.pipeline --db`, `python -m backend.pipeline.clustering.pipeline --db`, `python -m backend.pipeline.trends.pipeline --db`; see [NLP_HANDOVER.md](../docs/NLP_HANDOVER.md).

## Run the API

```bash
uvicorn backend.app.main:app --reload      # http://localhost:8000, interactive docs at /docs
```

| Endpoint | Parameters |
|---|---|
| `GET /api/topics` | `range` (`6h`, `24h`, `7d`), `source`, `sort` (`score`, `articles`, `growth`), `q`, `limit` (1–50, default 10), `offset` |
| `GET /api/topics/{topic_id}` | `range` |
| `GET /api/topics/{topic_id}/articles` | `range`, `source`, `limit`, `offset` |
| `GET /api/status` | — |

Full reference: [docs/API.md](../docs/API.md). What Hồng Anh, Giang, Vinh, Tuệ Anh must write into the database: [docs/PIPELINE_HANDOFF.md](../docs/PIPELINE_HANDOFF.md). Response shapes follow [docs/api-samples](../docs/api-samples/README.md); a test compares the field names against those sample files. Errors are `{"error": {"code", "message"}}`: 404 `topic_not_found`, 422 `invalid_parameter`.

How the numbers are worked out:

- Everything counts back from `data_as_of` of the latest `completed` or `partial` run **that has topic scores**. A run that only collected articles, or one still `running`, never replaces it in the rankings; `/api/status` still lists them.
- Counts are read from `articles` and `topic_articles`; the `topic_hourly_counts` table is not used.
- Overview ranks the topics that have a score in that latest run and at least one article in the range.
- `growth_pct` is `null` when the topic is `new` or the baseline period has fewer than `MIN_BASELINE` articles (`backend/app/config.py`, currently 5, a placeholder until Tuệ Anh sets it).
- A topic without a score row at all returns `status: null` and `score: null` in Topic Detail.
- CORS allows `http://localhost:5173`; set `ALLOWED_ORIGINS` (comma-separated) for other origins.

## What the import does

| Collector (SQLite) | PostgreSQL |
|---|---|
| `articles` | `articles` (new `article_id`; unique on `source_code, url`) + `article_feeds` |
| `polls` | `runs` + one `collect` row in `run_steps`; `data_as_of` = poll start, empty for `failed` |
| `feed_poll_metrics` | `feed_run_results` (`error_count > 0` → `error`) |

Collector poll statuses (`completed`, `partial`, `failed`) are already the API's run statuses, so they are copied as they are.

## Change the schema

Edit `backend/app/models.py`, then `alembic -c backend/alembic.ini revision --autogenerate -m "<what>"`, read the generated file, and run `alembic -c backend/alembic.ini check` (it must report no new operations).

## Tests

They wipe the database they use, so give them a throwaway one:

```bash
TEST_DATABASE_URL=postgresql+psycopg://topic:topic@localhost:5432/topic_test pytest backend
```

Without `TEST_DATABASE_URL` the tests are skipped.

## Not done yet

`topics`, `topic_articles`, `topic_scores` and `article_keywords` stay empty until the NLP, clustering and scoring steps (Giang, Vinh and Tuệ Anh) write to them, so on real data the topic endpoints return an empty list until then. The API is tested on a small hand-built dataset (`backend/tests/test_api.py`).

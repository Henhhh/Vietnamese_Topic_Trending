# Backend (P6-3 to P6-8)

PostgreSQL schema v1 ([docs/SCHEMA_REVIEW.md](../docs/SCHEMA_REVIEW.md)), SQLAlchemy models, Alembic migration, the import from the collector, and the REST API the frontend reads.

All commands run **from the repository root**.

## Set up

Commands are PowerShell. Use Python 3.12: the NLP step needs underthesea, which has no install for 3.14.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt underthesea scikit-learn openpyxl
```

`openpyxl` is only needed for the labelling and experiment scripts in `backend/experiments/`.

**PostgreSQL**, either of the two. The default `DATABASE_URL` is `postgresql+psycopg://topic:topic@localhost:5432/topic`; set the variable to use another database. The password `topic` is for local development only.

With Docker (reachable from this computer only):

```powershell
docker compose -f backend\docker-compose.yml up -d
```

With PostgreSQL installed on Windows, once, as the `postgres` superuser (`psql -U postgres`):

```sql
CREATE ROLE topic LOGIN PASSWORD 'topic' CREATEDB;
CREATE DATABASE topic OWNER topic;
CREATE DATABASE topic_test OWNER topic;   -- only for the tests
```

Then create the tables, the reference rows and import the collector's articles:

```powershell
$env:PYTHONPATH = "."
alembic -c backend\alembic.ini upgrade head     # creates the 13 tables and the unaccent extension
python -m backend.app.seed                      # 4 sources, 5 categories, 20 feeds; needed before any import
python -m backend.app.import_collector <copy of the collector .sqlite3>
```

Seed and import can be run again without creating duplicates. Copy the collector file first, because the collector writes to it all the time (the pipeline below makes its own copy).

## Run the processing pipeline

After the migration and the seed, one command imports the collector's articles and runs every step (about a minute for 10,000 articles):

```powershell
python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3
```

To repeat it (a run every 15 minutes, the collector's own pace), keep this running in a terminal next to the collector: `python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3 --every 15`. Run one instance only. A failed run is printed and the loop goes on; Ctrl+C stops it and marks the run in progress as failed. A run grows slower as the data grows. Closing the terminal or letting the PC sleep stops it, like the collector.

It reads a copy of the collector file, so the collector can keep running. Each run adds a `runs` row with the steps `collect`, `nlp`, `cluster`, `score`; the API shows it once it is `completed` (every feed read) or `partial` (some feed failed). If a step raises, the run is `failed` and the dashboard keeps the previous data. Without `--collector-db` it processes what is already in the database. Single steps: `python -m backend.pipeline.nlp.pipeline --db`, `python -m backend.pipeline.clustering.pipeline --db`, `python -m backend.pipeline.trends.pipeline --db`; see the handovers of [NLP](../docs/NLP_HANDOVER.md), [clustering](../docs/CLUSTERING_HANDOVER.md) and [trends](../docs/TRENDS_HANDOVER.md).

## Run the API

```powershell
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

- Everything counts back from `data_as_of` of the latest `completed` or `partial` run **that has topic scores**. A run that only collected articles, or one still `running`, never replaces it in the rankings. The run log on `/api/status` leaves out polls imported from the collector (see [docs/API.md](../docs/API.md)).
- Counts are read from `articles` and `topic_articles`. `topic_hourly_counts` (articles per topic, source and hour) is rebuilt by the clustering step as a stored time series; the API does not read it.
- Overview lists every topic with at least one article in the range. Those with a score in that latest run come first when sorted by score.
- `growth_pct` is `null` when the topic is `new` or the baseline period has fewer than `MIN_BASELINE` articles (`backend/app/config.py`, currently 3).
- A topic without a score in that latest run (nothing new in the latest 24 hours) returns `status: null` and `score: null`; the dashboard shows "—".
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

They wipe the database they use, so give them a throwaway one (never `topic`):

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://topic:topic@localhost:5432/topic_test"
pytest backend
```

Without `TEST_DATABASE_URL` the database tests are skipped. With Docker, create `topic_test` once: `docker compose -f backend\docker-compose.yml exec db createdb -U topic topic_test`.

## Back up and restore

With PostgreSQL installed on Windows, `pg_dump` and `pg_restore` are not on the PATH; call them from `C:/Program Files/PostgreSQL/<version>/bin/`.

```powershell
pg_dump -U topic -h localhost -Fc -f topic.dump topic
```

```powershell
pg_restore -U topic -h localhost -d topic --clean --if-exists topic.dump
```

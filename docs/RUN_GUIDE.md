# Run and demo guide (P1-7)

From a fresh clone to a demo, on Windows with PowerShell. All commands run from the repository root.

## What runs

| Part | What it does | Needed during the demo |
|---|---|---|
| PostgreSQL | stores articles, topics and scores | yes |
| Backend | the API at http://localhost:8000 | yes |
| Frontend | the dashboard at http://localhost:5173 | yes |
| Collector | reads the 20 RSS feeds every 15 minutes into `collector/data/collector.sqlite3` | only for new data |
| Pipeline | imports the collector's articles, finds keywords and topics, scores them | only for new data |

## Set up once

1. Install Python 3.12, Node.js 22.12 or newer, and PostgreSQL (or Docker).
2. Python environment, database, tables and reference rows: [backend/README.md](../backend/README.md), "Set up".
3. Frontend packages:

```powershell
npm --prefix frontend install
```

## Start everything

Open a terminal for each, in this order, and leave them open. In the pipeline and backend terminals, activate the environment first:

```powershell
.\.venv\Scripts\Activate.ps1
```

1. Collector (any Python 3.10 or newer):

```powershell
python -m collector
```

2. Pipeline, repeating. Wait for the collector's first poll to finish:

```powershell
python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3 --every 15
```

3. Backend:

```powershell
uvicorn backend.app.main:app --port 8000
```

4. Frontend:

```powershell
npm --prefix frontend run dev
```

Run one collector and one pipeline only. Closing a terminal or letting the PC sleep stops that part; turn sleep off on the machine that collects.

## Check that it works

- Open http://localhost:5173/status: the latest run is "Hoàn thành" or "Hoàn thành một phần", its four steps are done and the feed table shows when each feed was read.
- "Dữ liệu tính đến" in the top bar is less than half an hour old while the collector and the pipeline run.

Tests:

```powershell
python -m unittest discover -s collector/tests
```

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://topic:topic@localhost:5432/topic_test"; pytest backend
```

```powershell
npm --prefix frontend test
```

## Demo

The day before:

- Keep the collector running for at least two days without a break, so the latest 24 hours and the 24 hours before are complete; growth percentages compare the two.
- Back up the database ([backend/README.md](../backend/README.md), "Back up and restore").
- Go through the demo script once and choose the topics to open: topic names and numbers change with every run.

On the day:

- If the pipeline is not already running with `--every`, run it once; then start the backend and the frontend. Restart a backend that was started before the last `git pull`.
- Without internet the dashboard still works from the database (the font is bundled), but "Đọc bài gốc" cannot open the original articles, and a pipeline run adds nothing new.
- Show growth on the 24-hour range. The 7-day range has mostly "Chưa đủ dữ liệu", and "—" as the score of topics with nothing new in the latest 24 hours.

Follow the [demo script](FRONTEND_HANDOVER.md#demo-script-real-data-about-3-minutes) (about 3 minutes).

Answers to have ready:

| Question | Short answer | Details |
|---|---|---|
| How accurate are the topics? | 92% of article pairs in one topic are one event on the app's own topics (45 of 49 hand-labelled pairs, 95% CI 81-97%, one rater; 86% on the trial week) | [CLUSTERING_HANDOVER.md](CLUSTERING_HANDOVER.md) |
| How is the score computed? | Growth, article count, number of sources and novelty; the weights are not validated | [TRENDS_HANDOVER.md](TRENDS_HANDOVER.md) |
| Why no full article text? | Title and RSS description only, by decision | [NLP_HANDOVER.md](NLP_HANDOVER.md) |
| What if a feed fails? | The run is "partial" and uses the other feeds | `backend/pipeline/tests/test_full_flow.py` |

## When something is wrong

| What you see | Cause and fix |
|---|---|
| "Không tải được dữ liệu." | The backend is not running, or PostgreSQL is stopped |
| `ForeignKeyViolation ... articles_source_code_fkey` on import | The reference rows are missing: `python -m backend.app.seed` |
| `No module named 'underthesea'` | The environment is not activated, or it was made with Python 3.14 |
| `no finished collection in the database` | Give `--collector-db`, after the collector has finished one poll |
| Top bar time does not move | Reload the page first; if it is still old, the collector or the pipeline stopped: check their terminals |
| Port 8000 or 5173 already in use | An earlier backend or frontend is still running |
| A topic link says "Không tìm thấy chủ đề" | The topic was merged into another, or the topics were regrouped |

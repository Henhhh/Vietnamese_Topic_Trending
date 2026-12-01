# Progress plan

**Report submission:** 13 January 2027 · **Defense:** 20 January 2027

Legend: ✅ done · 🟡 in progress · ⬜ not started · ⛔ blocked · Last updated: 30 November 2026

## Pipeline roles (Thành, Giang, Vinh, Tuệ Anh)

| Milestone | Thành — Data | Giang — NLP | Vinh — Topic Detection | Tuệ Anh — Trend Analysis |
|---|---|---|---|---|
| **1. Common foundation** | ✅ RSS direction set; 4 sources × 5 categories (20 feeds) finalized | 🟡 Vietnamese processing approach finalized | 🟡 TF-IDF + cosine proposed as baseline | 🟡 Scoring factors identified; formula not finalized |
| **2. Sample outputs** | ✅ Final export of the 4,833 trial articles shared through a private Drive folder on 30 Nov (not in the repo, see [FEED_TRIAL.md](FEED_TRIAL.md)); the 24 Nov interim sample of 2,396 articles is in [samples](samples/) | 🟡 Sample cleaned text and keywords on first-day articles in progress | ⬜ Sample cluster with `topic_id` and article list | ⬜ Sample score, growth rate and article-count time series |
| **3. Core features** | ✅ Read RSS, normalize, deduplicate: built in [collector](../collector/README.md) (20 feeds, 15-minute polling, SQLite) | ⬜ Segment words, extract keywords, label clusters | ⬜ Group articles on the same event; keep cluster IDs across runs | ⬜ Rank topics, handle new topics, store score history |
| **4. Integration** | 🟡 Feed normalized articles into the pipeline: the collector normalizes and deduplicates, and the backend can import its database ([backend README](../backend/README.md)); how polls become pipeline runs is not decided | ⬜ Return keywords and topic labels | ⬜ Return clusters and representative articles | ⬜ Return ranking table and chart data |
| **5. Testing** | ✅ Collector tests cover broken feeds, missing dates, duplicates (38 tests) | ⬜ Check for overly generic or out-of-context keywords | ⬜ Check for wrongly merged or wrongly split events | ⬜ Compare against ranking by article count only |
| **6. Git / handover** | ✅ Collector and guide for adding sources are in the [collector README](../collector/README.md) | ⬜ NLP module with input/output examples | ⬜ Clustering module and evaluation results | ⬜ Formula, experiment results and how to re-run |

## Lead, backend and frontend (Hồng Anh, Hoàng, Hiếu)

| Milestone | Hồng Anh — Lead & Integration | Hoàng — Backend & Database | Hiếu — Frontend |
|---|---|---|---|
| **1. Common foundation** | ✅ Finalized Vietnamese scope, 3 MVP pages and 7 roles | ✅ FastAPI + PostgreSQL; database schema v1 written in [SCHEMA_REVIEW.md](SCHEMA_REVIEW.md) (29 Nov) | ✅ Figma Make has all 3 desktop pages |
| **2. Sample outputs** | ⬜ Finalize one shared sample dataset | ✅ Sample JSON for the 3 pages in [api-samples](api-samples/); the 3 open questions were answered (17–19 Nov) and Hoàng confirmed the contract unchanged (29 Nov, [SCHEMA_REVIEW.md](SCHEMA_REVIEW.md)) | ✅ Frontend data layer ([api.js](../frontend/src/api.js), [labels.js](../frontend/src/labels.js)) reads the sample JSON and filters it (sample mode); the article list follows the agreed `range` contract |
| **3. Core features** | ⬜ Write the orchestration flow for the processing steps | 🟡 Database, migration, collector import and the 4 API endpoints are in [backend](../backend/README.md) (merged 30 Nov); article counts per hour are not written yet; the 29 Nov review findings are not fixed (see the notes in [TASKS.xlsx](TASKS.xlsx)) | 🟡 All 3 pages, the shared top bar and the sidebar are built on sample data in the team repo; not yet connected to the real API |
| **4. Integration** | ⬜ Trial run from RSS to dashboard | ⛔ Replace the sample API with real data: waits for topics and scores (P5-6); with real data the topic list is still empty | ⬜ Connect the API; returning to the list keeps the filters |
| **5. Testing** | ⬜ Test the full flow, including when one source fails | ✅ Tests for filters, pagination and error responses on hand-built data: 43 pass with the database in UTC (Docker, 30 Nov); 1 fails with a Vietnam time zone; not yet run on real topics | 🟡 Vitest tests are in (`npm --prefix frontend test`, 69 tests): the data layer, the loading/empty/error states of every page and the original-article links; all 3 pages checked at 375 px and 768 px in the browser emulator and fixed; still to check: real devices |
| **6. Git / handover** | ⬜ Finalize the demo and the shared run guide | 🟡 [API.md](API.md), [SCHEMA_REVIEW.md](SCHEMA_REVIEW.md), [PIPELINE_HANDOFF.md](PIPELINE_HANDOFF.md) and the backend README are written; the Docker database steps ran on a second machine (30 Nov); README, port setting and outdated figures still to fix | 🟡 Handover and demo script drafted in [FRONTEND_HANDOVER.md](FRONTEND_HANDOVER.md); API config waits for the real API |

## Follow-up tasks from design decisions

Added on 16 November 2026 after the source list and the prototype inconsistencies were settled. Details are in [UI_STRUCTURE.md](UI_STRUCTURE.md) (section "Inconsistencies in the prototype") and [FEED_TRIAL.md](FEED_TRIAL.md).

| Person | Tasks |
|---|---|
| **1 — Lead & Integration** | ⬜ Orchestration keeps running when a feed fails and records the run as "Hoàn thành một phần" |
| **2 — Data** | ✅ Run the 7-day trial on all 20 feeds: 21–28 Nov, complete for all 20 feeds, average coverage 95.4% ([results](FEED_TRIAL.md))<br>✅ Map each source's category names to the 5 shared categories |
| **3 — NLP** | ⬜ Process title + RSS description as the input text (no full article text unless the trial shows it is needed) |
| **4 — Topic Detection** | ⬜ Keep `topic_id` stable across runs (required by the URL scheme)<br>⬜ Hand-check clustering on title + description after the trial |
| **5 — Trend Analysis** | ⬜ One trend score per topic, computed over the latest 24 hours<br>⬜ Growth for 6 giờ compares with the same hours on the previous day<br>⬜ Set the minimum baseline count below which no percentage is shown |
| **6 — Backend & Database** | ⬜ Store article counts per hour (the table exists; nothing writes to it yet)<br>✅ Store start time, end time and status for each run<br>✅ API accepts `range`, `source`, `sort`, `q` |
| **7 — Frontend** | ✅ Pages match the decisions in [UI_STRUCTURE.md](UI_STRUCTURE.md) (Figma is not updated; the docs are the reference); shared top bar and sidebar (note card, footer, drawer on small screens) are in; visual design restyled to the Figma export<br>✅ React Router: 3 routes, not-found page, and filters in the URL (Overview filters, Topic Detail range)<br>✅ Sample-mode API layer and Vietnamese labels (swap to `fetch()` at integration)<br>✅ Last, incomplete chart bucket is drawn as a dashed line (chart and sparkline) |

Thresholds waiting for trial data: description too short, clustering error rate too high, minimum baseline count. The trial summary (P2-5) was added on 30 November; the thresholds are to be set in week 3.

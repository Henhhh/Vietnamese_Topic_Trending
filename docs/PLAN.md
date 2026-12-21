# Progress plan

**Report submission:** 13 January 2027 · **Defense:** 20 January 2027

Legend: ✅ done · 🟡 in progress · ⬜ not started · ⛔ blocked · Last updated: 22 December 2026

Task-level status is in [TASKS.md](TASKS.md).

## Pipeline roles (Thành, Giang, Vinh, Tuệ Anh)

| Milestone | Thành — Data | Giang — NLP | Vinh — Topic Detection | Tuệ Anh — Trend Analysis |
|---|---|---|---|---|
| **1. Common foundation** | ✅ 4 sources × 5 categories (20 feeds) | ✅ underthesea segmentation and TF-IDF on title + RSS description | ✅ TF-IDF + cosine baseline, then single-pass clustering | ✅ Score from growth, article count, sources and novelty |
| **2. Sample outputs** | ✅ Trial articles exported; samples in [samples](samples/) | ✅ Sample keywords in [samples](samples/) | ✅ Sample topics in [samples](samples/) | ✅ Sample score, growth and time series |
| **3. Core features** | ✅ Read RSS, normalize, deduplicate ([collector](../collector/README.md)) | ✅ Segment words, extract keywords, label topics | ✅ Group articles on one event; topic IDs stay the same across runs | ✅ Rank topics, handle new topics, store score history |
| **4. Integration** | ✅ The pipeline imports the collector database every 15 minutes | ✅ Keywords and topic labels in the pipeline | ✅ Topics and representative articles in the API | ✅ Ranking and chart data in the API |
| **5. Testing** | ✅ Collector tests: broken feeds, missing dates, duplicates (38 tests) | ✅ Nine keyword methods checked by hand ([NLP handover](NLP_HANDOVER.md)) | ✅ Clustering methods compared on hand-labelled pairs ([clustering handover](CLUSTERING_HANDOVER.md)) | ✅ Compared with ranking by article count, rated by hand; one-part-left-out test ([trends handover](TRENDS_HANDOVER.md)) |
| **6. Git / handover** | ✅ [Collector README](../collector/README.md) | ✅ [NLP handover](NLP_HANDOVER.md) | ✅ [Clustering handover](CLUSTERING_HANDOVER.md) | ✅ [Trends handover](TRENDS_HANDOVER.md) |

## Lead, backend and frontend (Hồng Anh, Hoàng, Hiếu)

| Milestone | Hồng Anh — Lead & Integration | Hoàng — Backend & Database | Hiếu — Frontend |
|---|---|---|---|
| **1. Common foundation** | ✅ Vietnamese scope, 3 MVP pages and 7 roles | ✅ FastAPI + PostgreSQL; [schema v1](SCHEMA_REVIEW.md) | ✅ Figma Make has all 3 desktop pages |
| **2. Sample outputs** | ✅ Shared sample dataset | ✅ Sample JSON in [api-samples](api-samples/) | ✅ Data layer and pages on sample data |
| **3. Core features** | ✅ One command runs the four processing steps | ✅ Database, migration, collector import, hourly counts and the API ([API.md](API.md)) | ✅ 3 pages, top bar and sidebar |
| **4. Integration** | ✅ Runs from RSS to the dashboard | ✅ Real data in place of the sample API | ✅ Connected to the real API; going back keeps the filters |
| **5. Testing** | ✅ Full-flow test, including a failed feed | ✅ Backend tests (78 on 22 December, pipeline included) | ✅ Frontend tests (81); pages checked on real data and at phone width in the browser; not checked on a real phone or tablet |
| **6. Git / handover** | ✅ [Run and demo guide](RUN_GUIDE.md) | ✅ API, pipeline and database documents | ✅ [Handover and demo script](FRONTEND_HANDOVER.md) |

## Still open

| Item | Due | Status |
|---|---|---|
| Feature freeze (P1-6) | 27 December 2026 | 🟡 Testing before the freeze |
| Report (P1-8) | Draft 3 January, submit 13 January 2027 | ⬜ |
| Defense rehearsal | Before 20 January 2027 | ⬜ |

Known limits to state in the report: a topic lasts at most 48 hours, so the 7-day range rarely has a growth percentage; some topics group related but different events; the score weights are not validated; most hand labelling had one rater.

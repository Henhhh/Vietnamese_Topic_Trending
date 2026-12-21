# Frontend handover

Written on 17 November 2026 for Hiếu's milestone 6; connected to the real API on 5 December 2026 (P7-2). It covers how to run the frontend, how it is organized, how it talks to the API, and a demo script. The frontend now reads the FastAPI backend; the JSON in [api-samples](api-samples/) is used only by the tests.

Page behaviour (what each page shows and why) is in [UI_STRUCTURE.md](UI_STRUCTURE.md). This file is about the code.

## Run, test, build

All commands run from the repo root. Node.js 22 or newer is recommended (developed on Node 24; Vite 8 does not support old Node versions).

| Task | Command |
|---|---|
| Install dependencies (once) | `npm --prefix frontend install` |
| Backend at http://localhost:8000 (start it first, see [backend/README.md](../backend/README.md)) | `uvicorn backend.app.main:app` |
| Dev server at http://localhost:5173 (proxies `/api` to the backend) | `npm --prefix frontend run dev` |
| Tests (78, run once) | `npm --prefix frontend test` |
| Production build into `frontend/dist` | `npm --prefix frontend run build` |
| Serve the build locally | `npm --prefix frontend run preview` |

- If your terminal is already inside `frontend/`, leave out `--prefix frontend` and run `npm install`, `npm run dev`, `npm test`, `npm run build`. Using `--prefix frontend` from inside that folder looks for `frontend/frontend/package.json` and fails with `ENOENT`.
- Routes are `/`, `/topics/<topic_id>` and `/status`. The dev server and `preview` serve the app for any of these URLs. A real deployment needs a fallback rule that returns `index.html` for unknown paths, or opening a topic link directly will 404.
- `npm run build` prints a warning that one file is over 500 kB. That is Recharts; it is harmless for this project.

## Folder layout

```
frontend/
  vite.config.js        proxy /api -> localhost:8000; alias @samples -> ../docs/api-samples (tests only)
  src/
    main.jsx            router: /, /topics/:topicId, /status, * (not found)
    App.jsx             layout: Sidebar + TopBar + the current page
    api.js              the only file that knows where data comes from: fetch calls to /api
    sampleApi.js        test fixture: a fake server that answers from docs/api-samples (not used by the app)
    labels.js           Vietnamese labels and number/time formatters
    index.css           all styles: plain CSS taken from the Figma export (see "Visual design")
    pages/              OverviewPage, TopicDetailPage, StatusPage, NotFoundPage
    components/         Sidebar, TopBar, PageIntro, Metric, SummaryCards, FilterBar, TopicRow,
                        Sparkline, StatusBadge, TrendChart, ArticleItem, RelatedArticles, Icon
    *.test.js(x)        apiClient.test.js (api.js with a mocked fetch), sampleApi.test.js, labels.test.js, states.test.jsx
```

Libraries: React 19, React Router 7, Recharts 3, Vite 8, and the Inter font bundled through `@fontsource/inter` (no request to Google Fonts, so the demo works offline); tests use Vitest, Testing Library and jsdom. Nothing else is needed.

## Visual design

The look comes from the Figma Make export of the prototype (`VietTrend News Analytics Dashboard.zip`, kept outside the repo): its stylesheet was adopted and the components were rebuilt to its markup, class names included (`.metric-card`, `.trends-table`, `.badge`, …). Deliberate differences from the export:

- Type is scaled 1.1× with a floor of 11 px, because the export uses 7–11 px text that is hard to read.
- Charts use Recharts (the export draws SVG by hand), styled to match; the last bucket is dashed.
- One markup serves every width. The export renders separate desktop and phone lists; here the table rows turn into cards below 600 px with CSS.
- The time-range selector of Topic Detail sits in the page header and controls the whole page (decision 2 in [UI_STRUCTURE.md](UI_STRUCTURE.md)), not inside the chart panel.
- Article logos are coloured text initials, not images, because the data has no images.
- The export's sidebar collapse is a drawer opened from the top bar below 820 px; there is no collapse button on wide screens.
- The retry button on the stale-data banner is left out (no endpoint for it).

## How data flows

Pages call functions from `api.js` and never read JSON or call `fetch` themselves. API responses carry **codes** (`rising`, `partial`, …); `labels.js` turns them into Vietnamese text. Times arrive as ISO strings with `+07:00` and are always displayed in Vietnam time, whatever the viewer's time zone.

| `api.js` function | Endpoint | Used by |
|---|---|---|
| `getTopics({ range, source, sort, q, limit, offset })` | `GET /api/topics` | Overview |
| `getTopic(topicId, { range })` | `GET /api/topics/{topic_id}` | Topic Detail |
| `getTopicArticles(topicId, { range, source, limit, offset })` | `GET /api/topics/{topic_id}/articles` (agreed with Hoàng; returns `{ total, limit, offset, items }`, newest first) | Related articles |
| `getStatus()` | `GET /api/status` | System Status and the top bar |

Query parameter names and values are the ones in [api-samples/README.md](api-samples/README.md). A missing topic must be an `ApiError` with `status` 404; the Topic Detail page shows "Không tìm thấy chủ đề" for exactly that case and a generic error for anything else.

URL state lives in the query string and defaults are left out: Overview uses `range`, `source`, `sort`, `q`; Topic Detail uses `range`. Unknown values fall back to the defaults. Changing a filter pushes a history entry (so Back restores it), except typing in the search box and changing the range on Topic Detail, which replace the entry. "Quay lại danh sách" goes back one step when the user came from inside the app and links to `/` on a direct visit.

## The API connection

`api.js` has four functions that `fetch` relative URLs (`/api/topics`, `/api/topics/{id}`, `/api/topics/{id}/articles`, `/api/status`), with empty query values left out. Any failure ends as an `ApiError`: `status` is the HTTP status, and 0 when the server cannot be reached. A 404 means a missing topic and shows "Không tìm thấy chủ đề"; everything else shows the error state with "Thử lại". `SAMPLE_MODE` is `false`, so the "Dữ liệu minh họa" badges are gone.

- **Development:** Vite proxies `/api` to http://localhost:8000, so no address is hard-coded and CORS does not matter.
- **A built demo on another origin:** build with `VITE_API_URL=http://localhost:8000 npm --prefix frontend run build`, and add the origin where the page is served to `ALLOWED_ORIGINS` in the backend. Serving both from one origin (a reverse proxy for `/api`) needs neither.
- **Tests:** `states.test.jsx` mocks `api.js` and uses `sampleApi.js` for normal responses; `apiClient.test.js` checks the real `api.js` against a mocked `fetch` (query strings, 404, 5xx, network failure, invalid JSON).

What real data changed on the pages:

- **"Chưa đủ dữ liệu"** appears in the growth column for an older topic whose previous period had fewer than `MIN_BASELINE` articles (3). "Mới xuất hiện" is kept for topics with status `new`. Before, every missing percentage read "Mới xuất hiện".
- The System Status card for duplicates shows 0% instead of "NaN%" when a run read no articles.
- The 6-hour, 24-hour and 7-day numbers are the API's own, not derived from one sample any more. Overview still loads 4 topics at a time ("Xem thêm chủ đề").

## Known gaps

- Not checked on a real phone or tablet; layouts were checked at 375 px and 768 px in the browser emulator.
- No source logos or thumbnails on articles (not in the design notes or the sample data).
- The top bar reads the status on load and on every page change; on a page left open it does not refresh.
- The feed table on System Status has no per-feed "retry" because the API has no endpoint for it.
- Checked against the real API on 5 December 2026 in the desktop browser (Overview with 6h/24h/7d and sorting, Topic Detail, System Status, an unknown topic id), and again on 22 December 2026, including a narrow screen and a stopped backend. Not run through a built `dist` on another origin.
- The page design follows [UI_STRUCTURE.md](UI_STRUCTURE.md), not the Figma prototype, which was not updated.

## Demo script (real data, about 3 minutes)

Rewritten on 6 December 2026 for the real API (P7-6). The data changes every run, so the script names the kind of topic to pick and gives the 9 December values only as an example. Before the demo, run the pipeline once so the data is fresh (`python -m backend.pipeline.run --collector-db <file>`; see [backend/README.md](../backend/README.md)), start the backend, then `npm --prefix frontend run dev` and open http://localhost:5173.

1. **Overview.** Point out the top bar ("Dữ liệu tính đến" with the time of the last run), the three summary cards (articles in the range, topics found, feeds readable "20 / 20") and the ranked table with sparklines. The dashed end of each sparkline is the current, still-incomplete bucket. Say what the score is: a 0 to 100 relative index from article count, growth, novelty and number of sources (the note in the sidebar).
2. **Filters live in the URL.** Sort by "Mức tăng" on 24 giờ: topics with the largest rise over the previous period come first. Choose "7 ngày": the URL gets `?range=7d` and the numbers change; all topics of the week are listed, and those with nothing new in the latest 24 hours show "—" instead of a score. Sort by "Số bài viết" to bring up the largest topics of the week. Type a word without accents, for example `gia vang`: only the matching topics remain. Press "Xóa bộ lọc" to reset.
3. **Read the growth column honestly.** Some topics show "Chưa đủ dữ liệu" (the previous period had fewer than 3 articles) and some "Mới xuất hiện" (the topic started inside the window). Explain that the system shows no percentage rather than an unreliable one. On 7 ngày most topics show "Chưa đủ dữ liệu": a topic covers at most 48 hours, so it has no previous week (see [labels/README.md](labels/README.md)). Show growth on 24 giờ.
4. **Open a topic with several articles and sources** (on 9 December: "Nhiều khí tài của Nga, Mỹ lần đầu xuất hiện…", 22 articles from 4 sources). Show the header, the four cards and the chart with its dashed last bucket. Switch 6 giờ / 24 giờ / 7 ngày: article count, sources, growth and the chart follow the range, while the trend score stays the same ("tính trên 24 giờ gần nhất"; a topic with nothing new in that time shows "—"). Note that the growth card names its baseline.
5. **Related articles.** Pick one source in the filter. Click "Đọc bài gốc": it opens the original article in a new tab. Keywords and the source split are in the right column.
6. **Back keeps the filters.** Press "Quay lại danh sách" and show that the Overview filters from step 2 are still applied. (A list extended with "Xem thêm chủ đề" returns to its first 4 rows.)
7. **System Status** (sidebar). Show the pipeline of the latest run (collect, nlp, cluster, score), the 20-feed table and the run log (one line per pipeline run). A warning banner for a failing feed appears only when a feed really failed in the latest collection; with all 20 readable the list of warnings is empty. If asked what happens when a feed fails, explain "Hoàn thành một phần": the run still produced results from the other feeds. This is covered by the test `backend/pipeline/tests/test_full_flow.py`.
8. **Narrow screen.** Shrink the window (or use the browser's device mode): the sidebar turns into a drawer opened from the menu button in the top bar, and the table rows become cards.
9. **Error handling** (only if asked). Open `/topics/999999`: "Không tìm thấy chủ đề" with a link back, not a blank page. If the backend is stopped, the Overview shows "Không tải được dữ liệu." with a "Thử lại" button that works once the backend is back.

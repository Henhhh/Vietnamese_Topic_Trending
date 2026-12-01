# Week 1 checklist (16–22 November 2026)

Goal of the week: data collection is running, the API contract is agreed, and everyone knows what to do while data accumulates. Owner of this file: Hồng Anh (Lead). Update it as answers come in; when an item is confirmed, tick it and note the date.

Legend: `[ ]` open · `[x]` done.

## Thành — Data collection

- [x] Collector runs on all 20 feeds (4 sources × 5 categories), polling every 15 minutes. Checked 24 Nov: 20 of 20 feeds have polls.
- [ ] It runs on a machine that stays on for 7 days. Machine: ______ (not met: the machine was off at times, so the trial has gaps; it is judged as 7 calendar days with polls and the real coverage is reported)
- [x] Articles are stored, not only counts ([FEED_TRIAL.md](FEED_TRIAL.md), "Store the articles, not only the counts").
- [x] The metrics in FEED_TRIAL.md "What to record" are logged per feed (in the collector database; the summary is P2-5, due week 3).
- [x] Feed retention measured for all four sources (tables of 21 and 24 Nov in FEED_TRIAL.md).
- [x] Trial start date: 21 Nov 2026 15:47 (+07:00), from the first poll in the DB · expected end date (start + 7 days): 28 Nov 2026 15:47 (+07:00). Reported by Thành on 25 Nov.

## Hoàng — Backend and database

Answers to the open questions in [api-samples/README.md](api-samples/README.md). The frontend cannot connect to the real API until these are settled. Deadline: Sunday 22 November.

- [x] Question 1: is a separate `GET /api/topics/{topic_id}/articles` endpoint acceptable? Yes, with `range` added (answered 17–19 Nov).
- [x] Question 2: keep `sources` inside `overview.json`, or move it to its own endpoint? Keep it (answered 17–19 Nov).
- [x] Question 3: type of `topic_id` (integer in the sample). Integer, never reused (answered 17–19 Nov).
- [ ] Hoàng has reviewed the three sample JSON files and listed any field they want renamed. In progress (P6-2, due week 2).

## Giang, Vinh, Tuệ Anh — start from day-one data

They do not wait for the full 7 days ([FEED_TRIAL.md](FEED_TRIAL.md), "Do not block other roles").

- [x] Giang has the first day's articles and has started word segmentation and keywords (P3-1 in progress per the task sheet, 25 Nov).
- [ ] Vinh has started the TF-IDF + cosine baseline on them.
- [ ] Tuệ Anh has started the scoring formula on the first counts.

## Hồng Anh — Lead

- [ ] Message to Thành sent.
- [ ] Message to Hoàng sent.
- [ ] Message to the whole group sent (what each role does this week).
- [ ] Short sync meeting held (about 15 minutes): done, blocked, next. Date: ______
- [x] [PLAN.md](PLAN.md) updated from what each person reported (25 Nov).

## Hiếu — Frontend

Nothing blocking this week; the pages are built on sample data ([FRONTEND_HANDOVER.md](FRONTEND_HANDOVER.md)).

- [x] Re-check the frontend once Hoàng answers (field renames may touch `api.js`). Done 25 Nov: the article list now sends `range`.

## Risks to watch

| Risk | Sign | Action |
|---|---|---|
| Collection starts late | Thành has no start date by Friday 20 November | Escalate in the sync meeting; every missing day is lost data |
| Collector stops mid-trial | Gaps in stored articles | Ask Thành for a daily check; restart and record the gap |
| API contract still open | Hoàng has not answered by Sunday | Frontend keeps sample mode; connection moves to the next week |
| A source feed fails | Errors in the feed log | Keep going; this feeds the System Status page and the failure tests |

## End of week

Week 1 is done when: the trial has started with a date, Hoàng's three answers are in, Giang, Vinh and Tuệ Anh have first-day data, and PLAN.md reflects it. Anything left open moves to week 2 with the reason noted here.

**Status on 25 November:** the trial has a start date, Hoàng's three answers are in, Giang has first-day data and PLAN.md is updated. Still open and moved to week 2: Vinh and Tuệ Anh have not started on first-day data (P4-1 and P5-1 wait for P3-1; they can prepare on the interim sample), the messages and the sync meeting are not recorded as done, Hoàng's review of the sample JSON is in progress, and the trial gaps are the main risk: it ends on 28 Nov 15:47 only if no calendar day is missed.

---
sidebar_position: 48
title: Batch jobs Last N days window
description: How the Last N days box and N per place combine on /admin/batch-jobs, which steps honour them, and the launch preview count.
---

# Batch jobs: Last N days window

Issue [#2988](https://github.com/getcommunityone/open-navigator/issues/2988). The launch toolbar on
`/admin/batch-jobs` has two number boxes next to each other:

| Box | Sent as | Meaning |
|---|---|---|
| **N per place** | `n` -> env `N` | The most videos any one place gets in a run (default 25). |
| **Last N days** | `days` (1-365) -> env `DAYS` | Only videos dated inside the last N days. Blank = no limit. |

## How they combine

The window filters first and N caps second. Each place gets **the newest N videos dated inside the window**. A
place with 3 videos in the window gets 3; a place with 40 gets N. Setting only N is the old behaviour (newest N of
any age). Setting only days takes every video in the window, up to the N default.

A video's date is its upload date (`published_at`), or its meeting date (`event_date`) when there is no upload
time. The one predicate is `days_window_sql` in `llm.gemini.browser_policy_analysis`, used by every step and by the
preview, so they agree.

## Which steps honour it

| Step | How `DAYS` is applied |
|---|---|
| catalog | `--days` on `load_youtube_events_to_postgres.py` (as before) |
| captions | `--days` on `scrapers.youtube.backfill_jurisdiction_transcripts`, applied before `--newest N` |
| analyze / analyze-light / analyze-full | `--days` on `llm.gemini.meeting_transcript_policy`, applied before `--newest N` |
| reports-light / reports-full | same CLI with `--part-2-only`: only reports for videos dated in the window, then `--limit N` |
| each, all | the script passes `DAYS` to every sub-step above |
| discover, backfill | ignore it (they are not per-video date selections) |

The launch is remembered with its `days` in `launch.json`, so auto-resume after a stall or VPN drop relaunches the
same window.

## Launch preview

`GET /api/batch-jobs/launch-preview?step=&cohort=&states=&n=&days=` (admin only, read-only SQL) returns
`{jurisdictions, videos, by_state:[{state_code, jurisdictions, videos}]}`: for each place the plan would visit, the
videos the step would pick (at most N, inside the window), summed. Analyze-like steps (`analyze*`, `reports-*`)
count only videos that already have captions and pass the analyze filters; every other step counts catalogued
videos. The page shows both numbers before you click anything. The preview calls no YouTube and no model; paid
steps still need the explicit click.

Videos not yet catalogued are not counted: the catalog step finds them, so a catalog run can add to the number.

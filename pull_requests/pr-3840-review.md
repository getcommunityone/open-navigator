---
pr: 3840
branch: feat/3034-localview-captions-job
title: "feat(youtube): resumable job to fetch timed captions for LocalView meetings"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(youtube): resumable job to fetch timed captions for LocalView meetings

## Summary
This PR adds the first slice of #3034 (Refs, not Closes). `python -m scrapers.youtube.fetch_localview_captions` lists LocalView meetings that have no timed transcript, in priority order. It fetches their YouTube captions one video at a time, stores the segments in bronze, and reports fetched, no captions, failed and blocked, with coverage before and after. The review found two real issues, both fixed in 7f5007a:
- Webshare was not forced off, so the job could have used rotating proxy IPs, against AGENTS.md.
- The shared client retried once on its own after a block, before the job's back-off.

Nothing runs on merge: the job is a crawl the owner starts. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (new module, new tests, docs section), plus this review file
- Areas touched: packages/scrapers, web_docs
- Commits:
  - feat(youtube): resumable job to fetch timed captions for LocalView meetings
  - 7f5007a fix(youtube): LocalView caption job forces Webshare off and has no hidden retry on a block

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks (no web_app change) |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks (scrapers tests aren't in CI; they were run locally) |
| API Types | see PR checks |
| PR conventions | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The job reads the cookies path from the shared client and never logs it.
- Fabricated data in a served path: clean. The numbers in the tests are test stand-ins.
- Personal data: clean. Captions of public government meetings only.
- Destructive data changes: clean. The upsert only fills `segments` where they are NULL, and never deletes.

## Strengths
- Follows the #2726 sibling's storage rule: an existing row keeps its text and source, so its topic links don't change.
- Resumable through `bronze_transcript_fetch_attempts`, with a 30-day retry window.
- A block backs off and gets one retry, then the run stops, which matches the AGENTS.md YouTube rule. No home-line VPN retry.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in 7f5007a. `main` did not set `YOUTUBE_USE_WEBSHARE=0`. A machine with Webshare credentials would have sent the crawl through rotating proxy IPs. `main` now forces it off, and a test checks this.
- Fixed in 7f5007a. `fetch_transcript_simple` used `retry_on_block=True`, so each block cost one extra request before the back-off. The job now calls `fetch_transcript_from_api(..., retry_on_block=False)` through `fetch_one`, and a test checks this.
### 🔵 Nits / suggestions (Minor)
- `CANDIDATES_SQL` reads `gold.event_documents`, as the issue names. Moving it to the `public` view later would match "read the governed layer". This is an ingestion job, not a served path.
- `packages/scrapers/tests` isn't in the Backend Tests job, so these tests run only locally.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/, CLI via `python -m` | ✅ |
| Loguru logging | ✅ |
| Scraping rules (YouTube) | ✅ after 7f5007a |
| No paid model / Gemini | ✅ |
| Docs with the change | ✅ `topic-map-public-comment.md` |
| Conventional Commits, branch names issue | ✅ |

## Test Coverage
13 tests in `packages/scrapers/tests/test_fetch_localview_captions_3034.py`, all passing locally. They cover priority order, the SQL parameters, the upsert's SET list, the run report, back-off then retry, a second block stopping the run, repeated failures, `--limit`, coverage, the CLI help, Webshare forced off and no client-side retry.

## Verdict
approve-with-nits. Merge once the required checks are green. Running the job is for the owner.

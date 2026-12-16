---
pr: 3710
branch: feat/662-skip-jev-meta-below
title: "feat(scrapers): opt-in --skip-jev-meta-below caption gate in backfill_transcripts"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(scrapers): opt-in --skip-jev-meta-below caption gate in backfill_transcripts

## Summary
The PR adds the opt-in Phase 3 caption gate from #662 to `scrapers.youtube.backfill_transcripts`. With the flag unset, the candidate query doesn't change: a test checks that the query never names the screen table. With it set, one extra `AND` term leaves out only a video whose metadata screen row scores under `T`. A video with no row is never left out, and neither is a title with a #664 cue. The design page records when the gate may run by default. All of the issue's Done-when items are met.

## Scope of Change
- Files changed: 4 (about +190 / -3)
- Areas touched: packages (scrapers), web_docs, pull_requests
- Commits: feat(scrapers): opt-in --skip-jev-meta-below caption gate in backfill_transcripts; review file
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The change only narrows what a crawl fetches. It adds no request, no new host and no write.

## Strengths
- Safe by default. With no screen row, a missing table or no flag, the gate skips nothing.
- The gate sits in the SQL, before `LIMIT`, so a capped run spends its whole budget on kept videos.
- A parity test pins the mirrored keep kinds and title cues to `llm.typesafe`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The keep kinds and title cues are copied from `llm.typesafe`, because scrapers doesn't depend on llm. The parity test runs only where llm is importable (CI installs it).
- The tests stub the cursor, so the SQL's meaning is checked by its shape, not run on Postgres. Run it once with `--limit` on the owner's machine before relying on the gate.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/662-…`, `Closes #662` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | Flag on an existing package CLI |
| dbt for transformations | Yes | Candidate selection in an ingestion orchestrator, as before; no transformation |
| Privacy / scraping | Yes | The gate fetches less; nothing new is fetched |
| Docs | Yes | `jev-meta-and-scale-design.md` |
| Tests | Yes | New test file; each check fails without the change |

## Test Coverage
19 passed locally: the new tests plus the existing backfill tests (`video_ids`, transcript flag, VPN stop). `ruff check` adds no new findings.

## Verdict
approve-with-nits. Merge once the required checks are green.

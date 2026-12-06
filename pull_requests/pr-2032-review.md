---
pr: 2032
branch: fix/2013-swagit-meeting-date
title: "fix(scrapers): parse Swagit meeting dates from enclosing listing rows"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(scrapers): parse Swagit meeting dates from enclosing listing rows

## Summary

This PR fixes #2013, where all 399 Swagit meetings landed in `bronze.bronze_platform_meeting` with `meeting_date = NULL` (preventing their 389 agenda links from being published or read by `scrapers.platforms.doctext`). `_swagit_row_date()` now extracts the meeting date from the link text or its enclosing single-meeting row (`<tr>`, `<li>`, `<article>`, `<time>`, `<td>`/`<th>`, and `stripped_strings`), guarded against multi-meeting containers so dates never bleed across meetings. Both the should-fix item (`<time datetime="...T...Z">` ISO-8601 parsing) and all minor nits from the initial rubric review were resolved in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 3 (excluding this review file)
- Areas touched: packages/scrapers, web_docs
- Range reviewed: `1499809f..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean. Swagit is an explicitly listed public meeting vendor under `AGENTS.md`.
- **Destructive or bulky data changes:** clean; no schema change (`bronze.bronze_platform_meeting.meeting_date` already exists).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit)
- Added `_parse_swagit_date()` delegating to `_civicclerk_date()` + `parse_date()` so ISO-8601 `<time datetime="2026-11-24T18:00:00Z">` timestamps parse cleanly.

### 🔵 Nits (resolved in follow-up commit)
- Dropped the unused `video_id` parameter from `_swagit_row_date(tag)`.
- Checked `["td", "th"]` and `row.stripped_strings` so numeric dates in `<li>`/`<article>`/`<th>` also parse.
- Added unit tests for ISO-8601 `<time datetime>`, `<li>` numeric dates, and second-link date backfilling.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2013-swagit-meeting-date`, `Closes #2013`, issue #2013 has all 4 sections |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | No schema change |
| Docs | Pass | Updated `web_docs/docs/development/meeting-documents.md` |
| Tests | Pass | 48 pytest tests pass; live Swagit rerun dated 399/399 meetings and `doctext --platform swagit --dry-run` selects 389 agendas |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit.

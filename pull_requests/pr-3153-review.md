---
pr: 3153
branch: chore/638-survey-website-reason
title: "chore(scrapers): survey --apply keeps each blocked site's HTTP status and reason (#638)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: chore(scrapers): survey --apply keeps each blocked site's HTTP status and reason (#638)

## Summary

The meeting-source survey's `--apply` now writes `website_reason` (text) and `website_http_status` (integer, parsed from
reasons such as `http_403` by `http_status_from_reason`) into `bronze.bronze_jurisdiction_meeting_source`. The columns
are in the `CREATE TABLE IF NOT EXISTS`, and an idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` covers older
tables. The scoreboard shows the code and reason per blocked government when the columns exist. A row from before this
change says "HTTP status not recorded (survey ran before #638)".

## Scope of Change

5 files, +118/-44: the survey writer, the scoreboard, their tests, and
`web_docs/docs/development/data-center-agenda-scoreboard.md`.

## CI Status

Required checks were running at review time; merge waits for them. Agent run: 129 passed across the survey and
scoreboard test files, with the module imported from this worktree. `--apply` was not run against any database.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. The scoreboard page's table changed only its note wording, with no new codes or counts. The
  page says per-government codes appear after the survey is run again.
- Personal data: none (government websites).
- Destructive data changes: none. The schema change is additive.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. Ruff reports 6 more style findings on the touched files (84 vs 78), all rules that already fire across these files
   (`Optional[...]`), kept for consistency with the module.
2. The scoreboard page's generated table was edited by hand, not regenerated (that needs the live warehouse). It will
   match after the next survey `--apply` and a scoreboard regeneration.
3. Only `http_NNN`-style reasons yield a status. A captcha or timeout leaves `website_http_status` null, which is
   correct.

## Verdict

**approve-with-nits**

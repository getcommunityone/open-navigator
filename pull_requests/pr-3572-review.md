---
pr: 3572
branch: fix/3561-one-open-navigator-user-agent
title: "fix(scrapers): one open-navigator User-Agent for every fetcher, and the survey's home-line retry for a 403"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (claude-code; no subagent tool in this session), over the CI bot's heuristic pass
verdict: approve-with-nits
---

# PR Review: fix(scrapers): one open-navigator User-Agent for every fetcher, and the survey's home-line retry for a 403

## Summary

Closes #3561 and refs #3375. The PR adds `core_lib.http.USER_AGENT = "open-navigator/1.0 (communityone.com/about)"` and
points every fetcher in `packages/scrapers`, `packages/ingestion` and `packages/core-lib` at it. That includes YouTube
Discover, which said `OralHealthPolicyBot`, and the website survey, whose web-address string Legistar answers with 403.
`BaseAsyncClient` now defaults to the same constant. The survey gets the owner's one home-line retry for a 403 or a
challenge page, per host. There is no retry for a 429, for a vendor probe, or for Google or YouTube hosts. The named
exceptions are documented, and a package-wide guard test enforces the rule. CI is green and the local suites pass.
Verdict: approve-with-nits.

## Scope of Change

- Files changed: 71 (+570 / -162, without this review file)
- Areas touched: packages (core-lib, scrapers, ingestion), web_docs
- Commits: 046d3348e fix(scrapers): one open-navigator User-Agent for every fetcher, and the survey's home-line retry for a 403
- Range reviewed: `cbb66b528..046d3348e`

## CI Status

| Check | Status |
|---|---|
| Backend Tests (Python) | pass |
| Frontend Build | pass |
| Documentation Build | pass |
| API Types | pass |
| PR conventions | pass |
| CodeQL | pass |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys and no `.env` values. The contact email stays in the environment and isn't in the constant.
- Fabricated data in a served path: n/a. No `api/` or `web_app/` change.
- Personal data and privacy: clean. The PR removes disguised identities and adds none. The new retry follows the
  owner's 2026-12-08 rule: one try per host, after the host's gap, never for a 429, and never on Google or YouTube hosts.
- Destructive data changes: none.

## Strengths

- Evidence-led: a single live request each showed that Legistar returns 403 for the old survey string and 200 for the
  new one.
- The guard test fails on any new browser string or unnamed User-Agent literal in the three packages. It already
  caught one the sweep missed (`youtube_channel_enrich.py`).
- The retry tests mock both routes, so they make no network calls. The existing survey tests disable the home line
  with an autouse fixture, so they can't reach the real one.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py:99`: Discover's channel checks now send the
   honest string to youtube.com. Not live-checked against YouTube. The old value was also a non-browser bot string,
   so behaviour should match, but watch the `not_found` rate on the first run after a restart.
2. Ruff re-sorted the import blocks in about 25 touched files where the new `core_lib.http` import landed out of
   order. This is cosmetic churn and was limited to the files this PR disturbed.
3. `api/routes/openpublica_meetings.py:45` still sends its own `open-navigator (… https://github.com/…)` string. It is
   honest but outside the shared constant, and `api/` was out of this PR's scope.
4. Operational: `--retry-failed` never re-reads `blocked` sites. Re-surveying the 4,365 blocked sites with the new
   string needs `--resurvey` on a chosen set.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #3561 has all four parts and Story line; filed in Jira (SCRUM-2343, triage story) |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | n/a |
| New Python in `packages/` | yes | nothing added to `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Docs | yes | `jurisdiction-website-matching.md` ("One User-Agent (#3561)"), `data-center-meeting-sources.md` |
| Telemetry and logging | yes | loguru in the new retry |
| Tests | yes | guard test and 9 retry tests would fail on main |
| Shared libraries | yes | core-lib, scrapers and ingestion suites run, plus the root tests that import touched modules |

## Test Coverage

- Local: `pytest packages/core-lib/tests packages/scrapers/tests packages/ingestion/tests` gave 2452 passed and 1 failed.
  The failure is `test_youtube_vpn_guard.py::test_cli_prints_masked_status_and_exits_5`, which depends on test order.
  It fails the same way on origin/main, passes alone and in the scrapers suite, and is filed as #3573.
- The 19 root `tests/` files that import touched modules: 123 passed, 12 skipped.
- `ruff check`: same findings as main on the touched files.
- Not tested: live YouTube or government sites with the new string, beyond the one Legistar check.

## Verdict

approve-with-nits. Nothing blocks the merge. The nits are follow-up observations, not changes.

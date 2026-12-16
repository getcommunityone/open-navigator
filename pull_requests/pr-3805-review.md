---
pr: 3805
branch: fix/3795-fetch-identity
title: "fix(scrapers): identify YouTube and archive requests as open-navigator"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Codex Cloud independent reviewer and coordinator
verdict: approve
---

# PR Review: fix(scrapers): identify YouTube and archive requests as open-navigator

## Summary
Seven fetchers replace browser strings with the shared project identity. The change supplies yt-dlp with the header through its HTTP options, and covers both browser and direct requests. The two GPU runners get the additional shared library on their import paths. Offline tests pass and the VPN rules remain intact. Live compatibility remains open under #3795.

## Scope of Change
- Files changed: 12 (+57 / -65)
- Areas touched: packages, notebooks, web_docs
- Commits: b9c7788 fix(scrapers): identify YouTube and archive requests as open-navigator
- Range reviewed: `bea129f..b9c7788`

## Follow-up review

Backend Tests caught a stale assertion on 6664483. The proxy test expected no HTTP client even though the fetcher now supplies a session to set its identity. The updated test verifies the session type, shared User-Agent and unchanged proxy object together. The expanded offline run passed all 125 tests. The transcript module passed again after import sorting. The four scans remain clean. Fresh CI must pass before merge.

The GPU requirements check caught an unversioned loguru dependency. Both runtime definitions now match the existing loguru>=0.7 requirement. The 129 offline tests, including all four requirements checks, pass. No GPU job was started.

## CI Status at initial review
| Check | Status |
|---|---|
| Frontend Build | Pending |
| Documentation Build | Pending |
| Backend Tests | Pending |
| API Types | Pending |
| PR conventions | No result visible at review |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Secrets clean. Fabricated data clean. Personal data clean. Destructive data changes clean.

## Strengths
The existing identity test now covers six previously exempt files. The new test checks the two source trees and verifies the configured headers for metadata and archive audio. yt-dlp client-specific headers can still take precedence.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch and Refs #3795 match the four-section issue. Owner-machine verification remains open. |
| Conventional Commits | Yes | Scope and co-author trailer verified. |
| No fabricated data | Yes | No new served values. |
| New Python in packages | Yes | New test under packages/scrapers/tests. |
| Docs | Yes | Updated jurisdiction-website-matching.md and removed the obsolete exception. |
| Logging | Yes | No new logging. Modal installs loguru for the shared helper. |
| Tests and shared libraries | Yes | Relevant scraper and GPU runner tests passed offline. Full suite left to CI. |
| dbt, naming, keys, calendar years, UI filters and match evidence | N/A | No model or UI changes. |

## Test Coverage
The source scan failed on the old files. All 108 focused tests passed with network access disabled for the test process. Ruff reported 443 findings with no increase by file, rule or message against main. The notebook parses as JSON. The docs build was running at review. No GPU job ran and no live services were used.

## Verdict
Approve the offline portion subject to required checks. Keep #3795 open for the three VPN-protected checks on the owner's machine.

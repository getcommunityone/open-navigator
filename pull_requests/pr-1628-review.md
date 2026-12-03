---
pr: 1628
branch: feat/1623-data-source-refresh
title: "feat(batch-jobs): refresh public data sources from the batch-jobs page"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: claude (per-task reviewers + whole-branch reviewer subagents, coordinator verification); supersedes the automated #648 pass
head_sha: 27bc7efa46a1f5b8880c57e49a843ff5a7295eaa
verdict: approve-with-nits
---

# PR Review: feat(batch-jobs): refresh public data sources from the batch-jobs page

## Summary
Adds a "Data sources" panel to `/admin/batch-jobs` that previews and launches a re-download + reload of public sources
(TPC, LocalView, OpenStates bills, OpenStates officials). A YAML registry describes sources; pure gate functions refuse
billed sources, launches without `SOURCES_ALLOW_LAUNCH`, low Windows C: space, non-local warehouse DSNs and concurrent
runs; a runner executes download then load with atomic status files; the API lists live local bronze row counts and
launches detached jobs; a new LocalView Dataverse downloader verifies sizes. Every task passed a spec + quality review,
the whole branch passed a final review, and its three Important findings were fixed and re-reviewed clean. CI is green.
Approve with nits.

## Scope of Change
- Areas: packages/ingestion, api, web_app, web_docs
- 13 commits, f99d2716..27bc7efa (plus this review)

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | ✅ |
| Backend Tests (Python) | ✅ |
| Documentation Build (Docusaurus) | ✅ |
| API Types (OpenAPI -> TypeScript) | ✅ |
| PR conventions | ✅ |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The automated pass flagged `postgresql://…:…@` patterns; all 10 are test fixtures with the
  placeholder credentials `u:p` (`localhost`, fake `ep-x.neon.tech`, a deliberately malformed URL). The real warehouse
  password does not occur anywhere in the diff (searched: 0 matches). False positive.
- **Fabricated data:** clean. Unknown counts are `null` and render as `—`; no estimated numbers.
- **Personal data / privacy:** clean. Public datasets only; the downloader identifies as `open-navigator` and stops on
  HTTP errors (`raise_for_status`).
- **Destructive changes:** none. Refreshes never run dbt, never touch gold, and launches are off by default.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None open. Fixed during review: stale/zombie "running" status blocking launches (Task 4, 2 rounds); unverified
download sizes (Task 5); row counts read via the Neon-preferring resolver, crashed runs hidden, OpenStates officials
never refreshed (final review).

### 🔵 Nits (deferred)
- No delay between LocalView files / no explicit 429 backoff (few large files; `raise_for_status` stops).
- `refreshDataSource` parses JSON before checking `r.ok`; non-JSON error bodies show a SyntaxError.
- Panel does not show a query error; multi-table counts unlabeled on touch devices.
- Registry loader raises non-`ValueError` on malformed YAML shapes; `registry.yaml` relies on editable installs (same
  as `everyorg/causes.yaml`).
- Small read-then-replace window in the post-launch pid rewrite (self-heals on the child's next write).
- First live LocalView `--dry-run` should confirm Dataverse returns `originalFileSize`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1623 (four parts); branch `feat/1623-…`; `Closes #1623`; follow-up #1624 |
| Conventional Commits | ✅ | co-author trailers present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | nothing in `scripts/`; CLIs are `python -m` |
| dbt for transformations | ✅ | no SQL transformation logic; refresh never runs dbt |
| Docs | ✅ | design, plan, how-to-add, operating notes |
| Telemetry and logging | ✅ | loguru in packages |
| Tests | ✅ | 60 Python + 4 vitest; none touch DB/network/subprocess or set `TEST_PG_DSN` |

## Verdict
**approve-with-nits.** Nothing blocking; the nits above can follow.

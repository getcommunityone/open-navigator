---
pr: 4709
branch: feat/4366-zero-mentions-count
title: "feat(search): report meetings_searched on quoted zero-result queries (#4366)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: a117f32a2e3bdb8d52d11406e1e320cd12167bcc
verdict: approve-with-nits
---

# PR Review: feat(search): report meetings_searched on quoted zero-result queries (#4366)

## Summary
Attaches optional `meetings_searched` (`int`, 1-hour cached `count_documents(query=None, ...)`, wrapped in `asyncio.wait_for` + `try/except`) to `/api/search` responses only when a double-quoted exact-name search returns `0` matches across requested `meetings`/`documents` with no timed-out types. Wires `meetingsSearched` into `NothingFound.tsx` and `UnifiedSearch.tsx` to display `"No mentions found in N meetings we searched."`, updates `businesses-search.md`, and adds backend + Vitest unit tests. Dated Contract addition verified on `#4366`. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 6 (+128 / -4, excluding bot review file)
- Areas touched: api / web_app / tests / web_docs
- Commits: `a117f32a2` feat(search): report meetings_searched on quoted zero-result queries (#4366)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (omits field on error, timeout, or 0; never invents a count).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean (measured plain copy: `"No mentions found in N meetings we searched."`).
- **Destructive or bulky data changes:** clean.

## Strengths
- Clean graceful degradation via `asyncio.wait_for(timeout=SUBSEARCH_TIMEOUT_S)` and `try/except`.
- Reuses existing 1-hour cached `count_documents(query=None, ...)` for matching place/date scope.
- Never triggers on unquoted queries, non-zero results, or partial timed-out searches.
- Zero overlap with open PR `#4699`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/search.py:167-168`: `count_documents(query=None, ...)` counts transcript documents rather than distinct analyzed `event_meeting` rows when only `meetings` is requested (documented in code comment and `businesses-search.md`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4366-zero-mentions-count` (slug 19 chars <= 40); `Refs #4366`; Jira Attributes table (`MAP` / `MAP-6.1`); dated Contract note on `#4366` |
| Conventional Commits | Yes | `feat(search): ...` |
| Docs | Yes | Updates `web_docs/docs/development/businesses-search.md` |
| Tests | Yes | `pytest` `48 passed`, `vitest` `5 passed`, `ruff` clean |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: `pytest` (`48 passed`), `ruff` clean, `vitest run src/components/search/NothingFound.test.tsx` (`5 passed`).
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.

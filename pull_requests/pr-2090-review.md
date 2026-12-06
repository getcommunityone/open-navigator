---
pr: 2090
branch: fix/2089-homeless-anchor
title: "fix(llm): name homelessness in three homelessness propositions"
author: johnbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (a small wording change; no subagent)
verdict: approve
---

# PR Review: fix(llm): name homelessness in three homelessness propositions

## Summary
The PR rewords three homelessness propositions so they name homelessness, and updates their fixture `question_versions`. It traces to two wrong-topic misses in the saved known-answer results. The slugs don't change, and p3/p4 keep their versions. No paid run is in the PR. Approve.

## Scope of Change
- Files changed: 3 (`propositions.py`, `homelessness-and-shelters.yaml`, the design doc)
- Areas touched: packages, web_docs
- Commits: the fix commit for #2089
- Range reviewed: `e8d19069..fd3c1a8f`

## CI Status
| Check | Status |
|---|---|
| Required checks | Running; merge waits for them to pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The fixture passages are fictional and unchanged; only the version hashes changed.

## Strengths
- Root cause traced to specific saved misses, not guessed.
- The fixtures and the code move together, so the dry run would flag stale versions.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None. No other code, test or SQL uses the old wording (grep found none).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2089, four parts |
| Conventional Commits | Yes | |
| New Python in packages/ | Yes | Change is in `packages/llm` |
| Shared libraries | Yes | `pytest packages/llm/tests` passes: 705 |
| Docs | Yes | Design §3.13 |
| GPU / paid compute | Yes | No paid run here; the re-check runs in session 74 on the owner's yes given there |

## Test Coverage
Ran locally:
- `pytest packages/llm/tests`: 705 pass.
- Free dry run: no fixture problems, about $0.09 for the re-check.

## Verdict
**approve.** Merge when the required checks are green.

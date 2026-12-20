---
pr: 4993
branch: fix/4862-stable-comment-ids
title: "fix(comments): keep comment IDs stable across a slight re-split"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve
---

# PR Review: fix(comments): keep comment IDs stable across a slight re-split

## Summary
A slight caption timestamp shift used to mint new `comment_segment_id` values because the id hashes start and end. The write path now reuses the prior id when the new span still covers the old comment, and each old id is used once. Tests cover unchanged re-split, slight shift reuse, and the one-id-once rule. Verdict: approve.

## Scope of Change
- Files changed: 3 (+113 / -6) before the main merge; review covers the issue commits
- Areas touched: packages/ingestion, web_docs
- Commits: 322039891 fix(comments): keep comment IDs stable across a slight re-split
- Range reviewed: issue diff against the branch base

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean
- Personal data: clean; comment text stays in bronze as before
- Destructive data changes: clean; re-split still replaces a meeting's rows, now with reused ids

## Strengths
- Unchanged re-split already kept hash ids; the fix covers the slight-shift case the issue named.
- Matching is overlap-based and one-to-one, so two new comments cannot share one old id.
- Docs now point `#3035` item 6 at `#4862`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- No live warehouse re-split was run. The next write will apply reuse.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4862 |
| Conventional Commits | yes | |
| New Python in packages | yes | |
| Tests | yes | ingestion package 2190 passed |
| Docs | yes | topic-map-public-comment.md |

## Test Coverage
- `pytest packages/ingestion/tests/test_meeting_comment_segments.py`: 20 passed
- `pytest packages/ingestion/tests`: 2190 passed, 1 skipped
- `ruff check` on touched Python: passed

## Verdict
approve

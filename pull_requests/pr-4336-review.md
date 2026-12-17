---
pr: 4336
branch: fix/4299-passage-speaker-review
title: "fix(api): list a self-introduction speaker request instead of failing the review queue"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve
head_sha: 346ad4d79bef45d45406d5cd8998c933a6f3b1bb
---

# PR Review: list a self-introduction speaker request instead of failing the review queue

## Summary
`SpeakerClaimReviewOut.comment_source` allowed only `public_comment` and `meeting_comment`. A hide or remove on a self-introduction is stored as `passage_speaker` (#1281), and FastAPI rejected that value, so one such row made `GET /api/people/comments/claims` and the review route 500. The literal now includes `passage_speaker`. The list and the review of one such row return 200 in `tests/test_api_speaker_claims_review_1064.py`. Verdict is approve: the contract change is the one the issue named, and the regression test would have failed before it.

## Scope of Change
- Files changed: 3 (+36 / -3, excluding generated `web_app/src/lib/api.types.ts`)
- Areas touched: api / web_docs
- Commits: 346ad4d79 fix(api): list a self-introduction speaker request instead of failing the review queue
- Range reviewed: `main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not started at review |
| Documentation Build | not started at review |
| Backend Tests | not started at review |
| API Types | not started at review |

Local tests passed before the push. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No tokens, keys, or connection strings. The pre-commit secret scan passed.
- Fabricated data: clean. No figures are shown to a reader.
- Personal data: clean. The new test uses the existing fixture user and a comment id. The review response still omits user id and email. `display_name`, `gist`, and `note` are unchanged and are what the person typed, for the moderator only.
- Destructive data changes: clean. No deletes, drops, or warehouse writes.

## Strengths
- The response model is the only place the list failed, and that is what changed.
- The test inserts a `passage_speaker` row and calls both the list and the review route, which is the failure the issue describes.
- The people-claim page now names the three sources.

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
| Issue first | Yes | Branch `fix/4299-passage-speaker-review`; `Closes #4299`; the issue has Problem, Done when, Contract, Read first. No follow-up issue. |
| Conventional Commits | Yes | `fix(api): …` |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | No new `scripts/` file |
| dbt for transformations | Yes | No SQL change |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | None |
| Scope label matches filter | Yes | No browse surface |
| Match evidence on filtered tiles | Yes | No search tile |
| Docs | Yes | `people-claim-and-privacy.md` names `passage_speaker` on the moderator list |
| Telemetry and logging | Yes | Existing spans unchanged; nothing new is logged |
| Tests | Yes | Regression test on the list and the review route |
| Shared libraries | Yes | No `packages/` change |

## Test Coverage
`test_a_passage_speaker_request_is_listed_and_reviewed` stores a pending `passage_speaker` hide and checks the list and an approve both return that source. Existing review and claim tests still pass.

Run: `.venv/bin/pytest tests/test_api_speaker_claims_review_1064.py tests/test_api_speaker_claims.py -q` — 31 passed. `.venv/bin/ruff check` on the route and the review test — clean.

Not run: the live moderator screen (it lives in agile-navigator) and `npm run gen:api`. The committed `api.types.ts` union was updated to the same three values. API Types regenerates the file and type-checks consumers.

## Verdict
approve. Merge once Frontend Build, Documentation Build, Backend Tests, and API Types are green and the branch has no conflict.

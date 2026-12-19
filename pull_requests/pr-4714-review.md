---
pr: 4714
branch: feat/2982-topic-openpublica-comments
title: "feat(topics): include Open Publica public comments in topic_place_comment (#2982)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: a9b4ce5780b3b075ef3b07c529246339d9220957
verdict: approve-with-nits
---

# PR Review: feat(topics): include Open Publica public comments in topic_place_comment (#2982)

## Summary
Adds local (non-`serving`) contracted mart `topic_openpublica_comment` (PK `(openpublica_meeting_comment_id, topic_id)`, FKs to `openpublica_meeting_comment` and `curated_topics`, no speaker, no comment text) tagging non-official Open Publica comments against `curated_topics` with the exact word-bounded regex from `int_meeting_comment__flags`, holding out school boards (`#3011`), non-meeting recordings (`#3009`), and any `(video_id, topic_id)` already counted from YouTube (`meeting_comment`). Updates `topic_place_comment` with `youtube_comments` and `openpublica_comments`, adds 2 dbt unit tests, regenerates `topic_place_comment.odcs.yaml` (`214` valid), updates `api/routes/topics.py` (with `UndefinedColumnError` fallback) and `api.types.ts` (`+10` lines), adds API tests (`20 passed, 2 skipped`), and updates `topic-map-public-comment.md`. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 9 (+367 / -30, excluding bot review file)
- Areas touched: dbt_project / api / tests / web_app (generated) / web_docs
- Commits: `a9b4ce578` feat(topics): include Open Publica public comments in topic_place_comment (#2982)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`) | Pass |
| Detect Docker-relevant changes | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions (`linked issue`) / CodeQL | Pending on follow-up commit (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data / Privacy and data ethics:** clean. Zero speaker names and zero comment text stored in `topic_openpublica_comment`; stays local (no `serving` tag); excludes officials, school boards (`#3011`), and non-meeting recordings (`#3009`); nulls future `meeting_date > current_date` (`#472`); allow-lists `side`.
- **Nonprofit and neutral:** clean (source-split counts only).
- **Destructive or bulky data changes:** clean.

## Strengths
- Exact match to `#2982`'s Contract across `topic_openpublica_comment`, `topic_place_comment`, ODCS, API, and `api.types.ts`.
- Count-once rule prevents double-counting meetings present in both YouTube and Open Publica.
- Clean `UndefinedColumnError` fallback in `fetch_topic_place_comments` for pre-`#2982` serving copies.
- Zero overlap with open PR `#4713`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `dbt_project/models/marts/topic_openpublica_comment.sql`: `NOT IN (SELECT video_id FROM ...)` replaced with `NOT EXISTS (...)` in follow-up commit so a `NULL` `video_id` can never silently drop all rows.
- Pending live `dbt build --select topic_openpublica_comment topic_place_comment` (executes both dbt unit tests) once `hosting.dbt_guard` clears.

### 🔵 Nits / suggestions (Minor)
- `topic_openpublica_comment.sql`: added belt-and-suspenders `yt.video_id = 'openpublica:' || p.meeting_id` to the count-once join in follow-up commit.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/2982-topic-openpublica-comments` (slug 26 chars <= 40); `Refs #2982`; Jira Attributes table (`READ` / `READ-3.1`) |
| Conventional Commits | Yes | `feat(topics): ...` |
| Keys & contracts | Yes | Enforced contracts, PKs, FKs to `openpublica_meeting_comment` and `curated_topics` |
| ODCS & API types | Yes | `topic_place_comment.odcs.yaml` (`214` valid); `api.types.ts` `+10` lines |
| Docs | Yes | Updates `web_docs/docs/development/topic-map-public-comment.md` |
| Tests | Yes | `pytest` `20 passed, 2 skipped`; 2 dbt unit tests added; `dbt parse` exit 0 |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest tests/test_api_topic_places.py` (`20 passed, 2 skipped`), `models.odcs --check` (`214` valid), `dbt parse --no-partial-parse` exit 0.
- Pending: CI checks green, and live `dbt build --select topic_openpublica_comment topic_place_comment` after `hosting.dbt_guard` clears.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit (and build `topic_openpublica_comment` + `topic_place_comment` once `dbt_guard` clears).

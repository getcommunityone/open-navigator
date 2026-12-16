---
pr: 3820
branch: feat/3212-topic-screen-v2
title: "feat(llm): re-aim the Haiku caption screen at public sides and yes/no votes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(llm): re-aim the Haiku caption screen at public sides and yes/no votes

## Summary

`llm.claude.topic_screen` moves to `topic-screen-v2`. For each Tier 1 topic it now asks whether a member of the public
takes a side (`public_side`) or the officials take a yes/no vote (`vote`), and every yes still needs a caption quote
that code finds. The scorer reads one prompt version at a time and, for v2 rows, scores sides and votes against their
own labels. The reviewer found one should-fix: v1 rows also carry a `vote` kind, and they were being scored as if they
were v2. It also found one crash nit: a non-string `kind` raised `TypeError`. Both are fixed on the branch, with tests.
Nothing is paid for here: the capped first run waits for the owner's yes. Verdict: approve-with-nits, once required CI
is green.

## Scope of Change

- Files changed: 5 (`topic_screen.py`, `side_vote_score.py`, their two test files, `side-vote-scorer.md`)
- Areas touched: packages (llm), web_docs
- Commits:
  - 663416e feat(llm): re-aim the Haiku caption screen at public sides and yes/no votes
  - c2e6cf6 fix(llm): score sides and votes for v2 screen rows only, and never crash on a malformed row
- Range reviewed: `origin/main...c2e6cf6`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change.
- Personal data / privacy: clean. The prompt tags what was said (a public ask, a vote). It asks for no names or traits,
  and it excludes officials, staff and applicants from "the public".
- Destructive data changes: none. v2 rows are written under their own file name, and v1 rows are left alone.

## Strengths

- A yes is never turned into a skip: an unknown kind, an unknown topic, a malformed row or an unfound quote is
  `unverified`, and the meeting is read.
- The new file name means a v1 row is never reused for v2 (tested). The cost cap counts only v2 spend.
- The scorer's default stays `topic-screen-v1`, so the existing calibration is unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None open. One was found and fixed in c2e6cf6. In `side_vote_score.screen_report`, `meeting_by_kind` scored every
row, but v1's `V1_KINDS` include `vote`, so a v1 calibrate would have logged v1 numbers as if they were v2's. It now
uses only rows whose `prompt_version` is `topic-screen-v2`, and a test checks that v1 rows get no `meeting_by_kind`.

### 🔵 Nits / suggestions (Minor)

1. Fixed: in `topic_screen.check_topics`, a list or dict `kind` (or `topic_id`) raised `TypeError` from the
   `seen`-set lookup, and the caller catches only `ValueError`. It now becomes unverified (tested).
2. Open: `per_topic` still counts any kept row as a yes for the topic. v2's per-topic side and vote scores aren't split.
   The meeting-level split is enough to decide keep-or-drop.
3. Open: the prompt doesn't mention minors. It requests no traits or names, so nothing is inferred.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3212-...`, `Closes #3212` |
| Conventional Commits | Yes | Agent trailers present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | Existing CLIs extended (`--screen-version`) |
| dbt / Naming / Keys / Years | N/A | |
| Docs | Yes | `side-vote-scorer.md` |
| GPU and paid compute | Yes | Nothing run; the doc gives the capped command for after the owner's yes |
| Tests | Yes | 7 new tests (prompt, two kinds per topic, unasked kind, malformed row, v1 row not reused, per-kind scoring, v1 excluded, one-version loading) |
| Shared libraries | Yes | `pytest packages/llm`: 1602 passed, 4 skipped |

## Test Coverage

Run locally in a CI-like venv: `pytest packages/llm` passed (1602, 4 skipped), and `ruff check packages/llm/src/llm/claude/`
was clean. Not run: the capped v2 screen itself, which is paid and needs the local warehouse and caption cache.

## Verdict

**approve-with-nits.** Merge once the required checks are green. The first v2 run waits for the owner's yes, and its
result goes into `side-vote-scorer.md`.

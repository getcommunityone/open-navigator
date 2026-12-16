---
pr: 3941
branch: feat/3933-openpublica-question-sides
title: "feat(topics): read Open Publica residents' comments against a topic's own questions (#3933)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (the same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: feat(topics): read Open Publica residents' comments against a topic's own questions (#3933)

## Summary

Adds a package CLI that asks Claude Haiku which side each Open Publica resident comment takes on a topic's own
questions, with the checks, privacy rules and spending limits in code. Nothing has been sent and nothing is served: the
budget guard stopped the run, because the month's Haiku limit is already passed. Approve with nits.

## Scope of Change

- Files changed: 3, plus this review
- Areas touched: packages (llm), web_docs
- Range reviewed: `origin/main..feat/3933-openpublica-question-sides`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean; the SDK finds its own credential.
- **Fabricated data:** clean; nothing is served, and the docs quote only the dry run's figures.
- **Personal data:** names and street addresses are replaced before sending, possible minors and school board meetings
  are never sent, and the answers hold no speaker. `evidence` is stored in bronze only.
- **Destructive changes:** none. The CLI creates one new bronze table on its first real run and only inserts.

## Strengths

- A side needs words that are in the comment, so it can't rest on a made-up quote.
- The budget check runs before the table is made or a call is sent, and a test covers it.
- The cap is checked against each batch's worst case, so spending can't pass `--max-usd`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The prompt hasn't been tried on real comments. The docs require a hand check before any side is shown.
- Names inside the comment other than the speaker's own are not replaced. The Jev reader has the same limit.
- One comment can cover several speakers, so the counts will be comments, not people. The gold table should say so.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Refs #3933`; the issue stays open for the next parts |
| Conventional Commits | Pass | |
| New Python in `packages/` | Pass | `python -m llm.claude.openpublica_question_side` |
| Paid compute | Pass | no run; the guard and a cap are in code |
| Privacy | Pass | see Scans |
| Docs | Pass | `openpublica-question-sides.md` |
| Telemetry and logging | Pass | loguru; each call goes in the usage log |
| Tests | Pass | 17 |

## Test Coverage

17 tests with a fake store and a fake client: the answer checks, what is sent, the budget stop, the cap, failed calls,
the dry run and resuming. The selection ran against the local warehouse in the dry run (1,106 comments).

## Verdict

approve-with-nits: merge once the required checks are green.

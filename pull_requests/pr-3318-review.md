---
pr: 3318
branch: fix/3311-spoken-tally-wins
title: "fix(votes): serve the spoken tally over the read's and mark voice votes (#3311)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c201ce368b532ae65a3c834a464d935cc1b1ee3a
verdict: approve
---

# PR Review: fix(votes): serve the spoken tally over the read's and mark voice votes (#3311)

## Summary

Automated review (#648) for PR #3318 on `fix/3311-spoken-tally-wins`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/VoteCard.test.tsx`
- `web_app/src/components/home/VoteCard.tsx`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/compareLayers.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/transcript-votes.md`

## CI Status

See the PR checks on `c201ce368b53`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

- I ran the route's SQL against the local warehouse (AL, data centers, 24 read votes). Vr_4H8kdZdE becomes 5–2 from the roll call, with the read's 7–0 kept as `read_ayes` / `read_nays`. bV46SU4-ZQs is a voice vote with no opposition. One served tally changes in total.
- I found and fixed a wrong match in the first version: eNWbpVhnGDk's read 4–0 (6133 s) matched the 3–0 roll call on suspending the rules (6041 s), where the captions cut off after three answers. A transcript tally now wins only when it counts at least as many voters (`rule_wins`), and a test covers it.
- No made-up numbers: a voice vote carries no ayes or nays, and Open Publica counts are never overridden. The fallback without `meeting_vote` is tested. `meeting_vote` is already on the public serving list.
- verdict: approve

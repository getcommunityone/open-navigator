---
pr: 4201
branch: feat/4199-meeting-priority
title: "docs(web_docs): plan which meetings get a full read first"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code
head_sha: 6598b16e368b7419bbd03b67415ffea3f52f5a56
verdict: approve
---

# PR Review: docs(web_docs): plan which meetings get a full read first

## Summary

The plan for choosing which 2026 meetings get a full read first: a free text score, then Jev for decisions, then the
full read. Read against the measurements in #4199: the recall table, the 0.82, 0.73 and 0.84 figures and the meeting
counts match the issue. A later commit stops banning school boards (7 of 493 sampled score above the cut) and skips the
audio read where Open Publica already numbers the voices. Documentation only.

## Scope of Change

- `web_docs/docs/development/meeting-priority-plan.md`

## CI Status

See the PR checks on `6598b16e368b`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: none

## Strengths

- It leads with the arithmetic and says what each step costs and who must approve it.
- It states the limits of the test (the answer key was picked, not random) and sets a stop rule after 100 reads.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

None.

## Verdict

**approve**

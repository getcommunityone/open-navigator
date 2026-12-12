---
pr: 3350
branch: fix/3346-map-shows-disagreement
title: "feat(web_app): the topic map shows disagreement, with side names and a Divided colour (#3346)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 7815bd164e3cf978b648edf92c2597278f3ad614
verdict: approve
---

# PR Review: feat(web_app): the topic map shows disagreement, with side names and a Divided colour (#3346)

## Summary

Automated review (#648) for PR #3350 on `fix/3346-map-shows-disagreement`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `7815bd164e3c`.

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

Checked by the coordinator on 2026-12-12, in a browser and against the local warehouse.

- **Owner's ask** ("I need the map to show disagreement"). Met for the data we have. Alabama data centers shows the Divided headline, the plum counties and the "Divided" legend row. One-sided questions now say "Hardly anyone disagreed" instead of "15 of 15". Traffic and homelessness will show sides only after the paid re-read, which waits for the owner's yes.
- **Changed from the frontend agent's draft.**
  - The map's Divided rule used to mean any two sides at all, so a 14-to-1 county turned plum. It now uses the headline's 20% line (`DISAGREEMENT_FLOOR`, one constant shared by both). New test `readingDivided`.
  - The headline said "divided on allow a data center"; it now says "divided on whether to allow …".
- **Rules.** Every figure comes from the response, nothing is invented (CLAUDE.md, No Fabricated Data). The legend names the Divided colour only when it is drawn. Colours are unchanged except plum, which the reads maps never used before. The home numbers card and its rows are untouched (AGENTS.md).
- **Not changed, already like this before:** the area hover text keeps "spoke for it in N", and on the traffic map the legend lists "Lower the limit" and "Keep the limit" even where no county is coloured. Neither comes from this PR.
- **Checks.** API tests 89 pass. vitest: 2,603 for the full suite, then 390 in `src/components/home` after the wording fix. `tsc` is clean, and the `api.types.ts` diff is only the new fields.

Verdict: **approve**.

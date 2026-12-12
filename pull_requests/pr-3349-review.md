---
pr: 3349
branch: fix/3346-divisive-questions
title: "fix(questions): ask what people split on and name both sides, for all 7 topics (#3346)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: df9410a48a6c5f254f5851a396e6393bba951c80
verdict: approve
---

# PR Review: fix(questions): ask what people split on and name both sides, for all 7 topics (#3346)

## Summary

Automated review (#648) for PR #3349 on `fix/3346-divisive-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/topic_question.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_question.yml`
- `dbt_project/models/marts/topic_question.sql`
- `dbt_project/seeds/_schema_pass2_question.yml`
- `dbt_project/seeds/pass2_question.csv`
- `packages/llm/src/llm/claude/meeting_pass2.py`
- `packages/llm/src/llm/claude/question_seed.py`
- `packages/llm/src/llm/claude/tests/test_meeting_pass2_sides.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/tests/test_question_seed.py`
- `web_docs/docs/development/meeting-reading-tables.md`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `df9410a48a6c`.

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

Checked by the coordinator on 2026-12-12, against the local warehouse.

- **Scope.** The questions and their side names only. Nothing is re-read; the paid stance re-read waits for the owner's yes. `PROPOSITIONS`, which the Jev readings use, is unchanged. The 12 kept slugs are byte-identical, so their stored reads stay valid.
- **Found and fixed here.** The new slugs had no colour direction in `api/topic_readings.py` or `web_app/src/utils/propositionColor.ts`. They would have drawn "for" in teal, so license plate cameras and clearing camps would have shown as the protective colour, against the owner's rule. I added directions to both tables per the existing rules. The traffic questions and the data center incentive are marked `proposed` for the owner to confirm. `tests/test_api_topic_readings.py` passes 68 and the colour vitest files pass 11.
- **Data.** The seed table needed the two new columns before `dbt seed`. I added them with `ALTER TABLE … ADD COLUMN`, which is additive. `pass2_question` and `topic_question` were rebuilt: 21 questions, 28 of 28 pass. The removed questions leave the topic maps when `topic_place_reading` next rebuilds. Their reads stay in bronze.
- **Follow-up (part B, #3346):** the page and map use `for_label` and `against_label`, add the "Divided" colour, open on the most divided question, and apply the 20% "Hardly anyone disagreed" rule.
- **Scans.** No secrets, no fabricated values, no personal data, nothing deleted.

Verdict: **approve**.

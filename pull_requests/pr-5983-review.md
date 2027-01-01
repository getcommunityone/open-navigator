---
pr: 5983
branch: feat/5982-vote-vs-discussion-reasons
title: "feat(reasons): split topic question reasons into votes (decisions) and general discussion (#5982)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: read-only review subagent
verdict: approve-with-nits
---

# PR Review: feat(reasons): split topic question reasons into votes (decisions) and general discussion (#5982)

## Summary
This PR replaces the hardcoded slug-based question-kind pill on topic question reason cards with a real-data split derived from `meeting_reading_vote`: **Reasons from votes (decisions)** (`decision_context = 'vote'`) and **Reasons from general discussion** (`decision_context = 'discussion'`). It appends `decision_context` at column 24 of `intermediate.int_topic_place_reason_speaker` (preserving columns 1–23 for `CREATE OR REPLACE VIEW`), adds it to the grain/PK of `topic_place_reason` and to `topic_place_reason_person` (with matching schema YAMLs and ODCS/ODPS contracts), caps `REASONS_PER_SIDE` independently per `(decision_context, side, voice)` in the API with a 3-tier schema fallback, updates `SideReasons` to render only non-empty sections without duplicating `noReason` or using `"frame"`/`"frames"` in visible UI text, and updates `web_docs/docs/development/side-reasons.md`.

The core design works cleanly and passes all security, privacy, neutrality, content-safety, and contract scans. Verdict is **approve-with-nits**. Both Should-fix items and Nits #1 and #4 were addressed in the follow-up commit on this branch right before merge (see Addressed below).

## Scope of Change
- Files changed: 14 (+332 / -106, excluding generated file `web_app/src/lib/api.types.ts`, +5 / -0)
- Areas touched: api / web_app / web_docs / dbt_project
- Commits reviewed:
  - `25c25ff95a804f7d0b5e943a17a70ecf2d632a00` feat(reasons): split topic question reasons into votes (decisions) and general discussion (#5982)
  - `628fe6d60f04184d93a12708711f95b7fea23269` chore(contracts): update open-navigator-public-api ODPS description for topic_place_reason (#5982)

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean
- **Fabricated data in a served path:** clean
- **Personal data & privacy:** clean
- **Nonprofit and neutral:** clean (no `"frame"`/`"frames"` in visible UI text)
- **Content safety:** clean
- **Banned third-party sources (`CareQuest`):** clean
- **Destructive or bulky data changes:** clean (`int_topic_place_reason_speaker` preserves columns 1–23 in order, `decision_context` appended at column 24)

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking) — **ADDRESSED in follow-up commit**
1. **`dbt_project/models/intermediate/int_topic_place_reason_speaker.sql` — Removed redundant second `union` branch in `voted_topic_meetings`** that leaked `local-taxation`/`water-fluoridation` votes onto unrelated sibling questions in `jobs-and-workforce`/`access-to-health-care`. Keeping `select distinct v.video_id, v.topic_id` with `vm.topic_id in (s.topic_id, q.topic_id)` already matches both cross-topic questions directly without affecting siblings.
2. **`web_docs/docs/development/side-reasons.md` — Updated lines 38–40 and 151** to document `decision_context` in the grain table and clarify that unsplit `no_reason_speakers` stays behind the ⓘ when sections are split by `decision_context`.

### 🔵 Nits / suggestions (Minor)
1. **`web_app/src/components/home/sideReasons.ts:224`** — Gated the split-sections sentence in `basis` on `hasContext` (**addressed**).
2. **`web_app/src/components/home/sideReasons.ts` / `HomeShapeMap.tsx` / `questionReads.ts`** — Unused `questionKind` UI plumbing (deferred, minor).
3. **`api/routes/topic_question_readings.py:54,111,1080`** — Stale comments/docstrings on `REASONS_PER_SIDE` (deferred, minor).
4. **`web_app/src/components/home/sideReasons.test.tsx`** — Added explicit assertion `expect(html).not.toContain('gave no reason.')` in split test (**addressed**).
5. **`web_app/src/components/home/sideReasons.ts`** — Hypothetical mixed `null` + non-`null` `decision_context` rows (prevented by dbt `not_null`).
6. **`web_app/src/components/home/sideReasons.ts`** — Empty-side copy inside a section (accurate for listed reasons).

## Verdict
**approve-with-nits** — No blocking issues found. All Should-fix items and key nits addressed in the follow-up commit; verify all required CI checks pass green before merge.

---
pr: 6029
branch: feat/6027-speaker-orgs-and-official-ids
title: "feat(side-reasons): tie speakers to stated businesses/orgs and official profiles (#6027)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research-subagent (independent read-only review; findings resolved)
verdict: approve-with-nits
---

# PR Review: feat(side-reasons): tie speakers to stated businesses/orgs and official profiles (#6027)

## Summary

Independent read-only review found 1 Blocking issue and 6 Should-fix items on the initial push (`e15857da6`). All 7 have been fixed and re-tested on this branch before merge.

## Findings Resolved

### 🔴 Blocking (resolved)
1. **Unscreened `speaker_org_name` from `capacity.py` reaching served `topic_place_reason_person` (#4997):** Added bracket (`[` / `]`) rejection and fail-closed `is_unsafe_speech` check to `capacity._clean_group()`, plus `not like '%[%'` / `not like '%]%'` guards in `meeting_speaker_capacity.sql`, with automated tests in `test_capacity.py`.

### 🟡 Should fix (resolved)
2. **`ReadReason` schema drift vs `web_app/src/lib/api.types.ts`:** Removed the 4 unused duplicate fields from `ReadReason` (`person_id`, `representing_organization`, `representative_role`, `master_org_id` belong strictly on `ReasonPerson`, matching `api.types.ts` field-for-field).
3. **`side_reasons._is_unsafe()` failed open on `ImportError`:** Changed to fail closed (`return True`) and added a test rejecting unsafe `org_evidence_quote`.
4. **`i'm (?:here )?(?:with|at)` risked tying venues/churches/hospitals to private residents:** Dropped `at` from that clause (`with` only; `of|for|with|at` only after explicit role nouns). Added negative tests for `"I'm here at First Baptist Church."` and `"I'm at Memorial Hospital."`.
5. **Cross-state national `mdm_organization` fallback for local businesses:** Removed national fallback for for-profit/local businesses in both `meeting_speaker_capacity.sql` and `meeting_reading_side_reason.sql` (now unique IRS nonprofit OR unique same-state match only; unmatched stated local business names stay preserved unlinked).
6. **Missing `s.speaker_group <> 'official'` guard in `meeting_reading_side_reason.sql`:** Selected `speaker_group` from `meeting_reading_side` and gated `org_quote_served`, `org_name_kept`, and `org_role_kept` on `speaker_group <> 'official'`.
7. **`_GENERIC_OWNED_WORDS` rejected valid multi-word orgs:** Restricted `_GENERIC_OWNED_WORDS` check to single-word names only and added a test for `"Home Builders Association"`.

## Nits (non-blocking)
- Updated stale `side-reasons-v2` example command and `"The applicant"` copy in `web_docs/docs/development/side-reasons.md`, plus `meeting_speaker_capacity.sql` header comment.
- Optional future follow-ups: add `relationships` dbt tests on `person_id` / `master_org_id` and update `capacity-v1` mention in `_schema_stg_meeting_speaker_capacity.yml`.

## Verdict

**approve-with-nits** — All Blocking and Should-fix items resolved.

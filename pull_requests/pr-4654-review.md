---
pr: 4654
branch: feat/4636-topic-document-link
title: "feat(topics): link curated topics to meeting minutes and agendas"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: research subagent (read-only)
verdict: approve-with-nits
---

# PR Review: feat(topics): link curated topics to meeting minutes and agendas

## Summary
Adds the contracted dbt mart `topic_document_link` linking curated topics (`int_topic_phrase`, respecting `curated_topic_link_rule.min_phrase_hits`) to agenda and minutes PDF body text from `event_meeting_document`, publishes it via `publish_public_serving.sql` and `sync_public_to_neon.py`, extends `GET /api/topics/{topic}/meetings-by-place` with opt-in `include_documents=true` (preserving default recording-only behavior for `CountyMeetingPager`), and updates `TownTopicMoments` and working docs.

No Blocking defects. Six Should-fix findings were raised by the read-only reviewer; findings #1, #2, #4, #5, and #6 (plus nits and extra edge-case tests) were fixed in the follow-up commit on this branch, and #3 (`topic_document_link.sql` query-plan optimization) is tracked as follow-up issue #4655.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** Clean.
- **Fabricated data in a served path:** Clean.
- **Personal data / Privacy and data ethics:** Clean after Should-fix #1.
  - `redact_response` covers `SNIPPET_FIELDS | {"snippet", "meeting_title"}`.
  - `screen_first_person_status` runs in `topic_document_link.sql`, backed by `assert_topic_document_link_no_first_person_status.sql`.
  - `not_student_event("d", "meeting_title")` is NULL-safe under the `LEFT JOIN`.
  - Tested on real Tuscaloosa County shelter minutes: `2026-11-04` (`2979701`) redacts `Kevin Jenkins` → `Kevin J.`, `2025-08-27` (`2793657`) redacts `Mr. Sahm` → `Mr. S.`.
- **Nonprofit and neutral:** Clean. Neutral labels and wording only.
- **Destructive or bulky data changes:** Clean (`gold.topic_document_link` is ~21 MB, 31,214 rows).

## Findings & Resolution

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **`jurisdiction_type` missing from `_TOPIC_PLACE_DOCUMENTS_SQL` (Fixed).**
   - Selected `coalesce(j.jurisdiction_type, d.jurisdiction_type) AS jurisdiction_type`, exposed it on `TopicPlaceMeeting`, regenerated `api.types.ts`, and added `test_include_documents_school_district_redacts_given_names` verifying `[name]` masking even when the district name and meeting title omit school keywords.
2. **External document URLs rendered without an `http(s)` scheme guard (Fixed).**
   - Wrapped `m.url` with `safeUrl(m.url) ?? undefined` in `momentLink` (`web_app/src/utils/townTopicMoments.ts`), and added a test confirming `javascript:alert(1)` yields `href: undefined`.
3. **`topic_document_link.sql` defeats GIN index and parallelism (1,542s initial build) (Deferred → #4655).**
   - Opened follow-up issue #4655 (`action-item, enhancement`) to mirror `int_transcript_keyword_topic.sql` (`#2683`, `#3049`, `#3648`).
4. **`dedupeTopicMoments` dropped agendas from a different body on the same date (Fixed).**
   - Included normalized `meeting_title` in `bodyDayKey` and added a test keeping minutes from `County Commission` alongside an agenda from `Finance Committee` on the same date.
5. **Count and link label mismatch for document-only places (Fixed).**
   - Updated `TopicPlaceMeetings.total` description to note linked documents when `include_documents=true`, and updated `TownTopicMoments.tsx` to show `"More on this topic →"` (not `"All N meetings →"`) when no recordings are present.
6. **`content_tsv` includes `meeting_title` and `body_name` (Fixed in doc comment).**
   - Clarified `topic_document_link.sql` header comment that title/body can contribute toward `min_phrase_hits >= 2` while `evidence_passage like '%<mark>%'` ensures at least one matched phrase sits in body `content`.

### 🔵 Nits (Applied)
- Replaced `inv_date` char math in `_place_item_sort_key` with `date.fromisoformat` negated tuple.
- Noted `(curated topics only, ignored for data-centers)` in `include_documents` OpenAPI description.
- Changed `basisCaption` wording to `"Residents named in the record are shown as \"First L.\""`.
- Added `~21 MB` note in `sync_public_to_neon.py`.
- Added tests for same-date tie-breaking (`meeting` → `minutes` → `agenda`), undated items sorting last, `include_documents=true` ignored on `data-centers`, standalone `agenda` (`"Open the agenda"`), and unknown `document_type` (`"Open the document"`).

### Remaining Nits (non-blocking, not changed here)
- `screen_context` window is centered on the first regex hit `p.pos` (matches `topic_transcript_link.sql`).
- `web_app/src/api/topics.ts` keeps `kind?: 'meeting' | 'document'` optional while generated `api.types.ts` marks it required with default `"meeting"`.

## Verdict
**`approve-with-nits`** — All reviewable Should-fix findings addressed (with #3 tracked in #4655). Ready to merge once required CI checks are green on the latest commit.

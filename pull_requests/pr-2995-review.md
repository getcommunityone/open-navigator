---
pr: 2995
issue: 2961
verdict: approve-with-nits
---

# PR #2995 review

Reviewed against `.claude/review-rubric.md`. A read-only reviewer read the merge-base diff, and each finding was checked against the code.

- **Issue and branch:** `fix/2961-topic-map-comments`, `Closes #2961`; the issue has all four parts.
- **Scans:**
  - No secrets.
  - No fabricated data: every count comes from `meeting_comment` rows, with 0 when nobody commented or the mart is missing.
  - No personal data served: the `public.meeting_comment` projection's explicit column list leaves out `question_text`. `question_text` is null for a possible minor. `topic_place_comment` carries counts only.
  - No destructive data change in the diff. The local restore of `bronze_speaker_topic_stance_jev` is recorded on #2983, with the owner's yes.
- **Correctness:**
  - The question regex is valid Postgres ARE (`{3,250}` stays under the 255 repeat limit). `distinct on` with ordinality keeps the first question left after the procedure filter.
  - `unnest(topic_ids)` counts a comment once per topic, since `curated_topics` ids are distinct. A `CASE` puts each comment in exactly one bucket.
  - PK `(topic_id, jurisdiction_id)` and FK → `jurisdictions` are declared. The mart is published with a state filter.
  - The API uses bound parameters, and a missing mart falls back to zero counts (tested).
  - `commentMode` applies only outside data centers and where the reading colours nothing, so meeting and comment units never mix.
- **Fixed in review:** the `meeting_comment` description said "No text is carried". It now names `question_text`, and the ODCS contract was regenerated (`--check`: 157 current).
- **Nits, not fixed:**
  - In comment mode the hover and key say "speakers": the data-centers speaker-mode wording, reused so the key lines up with #2952. Each count is a comment segment.
  - A comment that takes a side and also asks a question counts on its side (documented).
  - No dbt data tests for the regex or the bucketing.
- **Verification:**
  - `pytest tests/test_api_topic_places.py`: 11 passed, 2 skipped.
  - vitest: positionPlaces, TopicCountyMap, MapMeetingKpis and round37 pass. `tsc` is clean.
  - ruff: no new findings.
  - The local dbt chain built: `meeting_comment` 252,276 rows, `topic_place_comment` 9,277.
- **Docs:** `web_docs/docs/development/topic-map-public-comment.md`.

No blocking findings.

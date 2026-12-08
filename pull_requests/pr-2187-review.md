---
pr: 2187
issue: 2182
branch: feat/2182-where-its-moving
reviewer: claude (agent /pr-review)
reviewed_at: 2026-12-06
verdict: approve-with-nits
---

# PR #2187 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2182-where-its-moving`, `Closes #2182`; the issue has all four parts. The contract
  changes (no "2+ meetings = debate" rule, no `jurisdiction_type`, added `status_basis` and `counts`) are in a dated
  comment on the issue.
- **Scans:**
  - No secrets.
  - No warehouse changes: read-only over `public` views.
  - No fabricated data: every status comes from a reading, and `status_basis` names the reading and its date.
  - Personal data: passages go through `redact_response(SNIPPET_FIELDS)` like every other served passage, so private
    speakers become "First L.". No new personal fields.
  - Built from our meetings only: nothing is taken from another product's list.
- **Correctness:**
  - `place_status` takes the strongest status across a place's meetings, newest first. One side only is not a
    debate (tested).
  - `DISTINCT ON (video_id)` keeps one link row per meeting. Readings are folded to flags per meeting before the
    places are grouped in Python.
  - Counts are taken over all places before `limit`. `days` is bounded 7..180 (422 outside). Unknown topic → 404.
    An unpublished view → `available: false`.
- **UX rules:**
  - The scope label matches the filter.
  - Each tile shows its highlighted passage (match evidence) and the meeting link.
  - Statuses are words, not map colours, and one line explains them.
- **Verification:**
  - pytest 4/4, vitest 19, `tsc` exit 0.
  - Live check: homelessness 74 places, traffic safety 81.
  - Browser check, nationally and for California.
- **Docs:** new page `web_docs/docs/development/where-its-moving.md`.

## Nits (not blocking)

- 🔵 The query takes about 4 s for homelessness under the current machine load (it scans `topic_transcript_link` by
  date, then the readings). Worth an index on `topic_transcript_link (topic_id, event_date)` if it stays slow on a
  quiet machine.
- 🔵 "Acted on" counts any adopted item on any of the topic's questions, including routine contracts (Tuscaloosa's
  rehousing budget move). `status_basis` says exactly what it was, so the reader can judge.

No blocking findings.

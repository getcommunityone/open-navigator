---
title: Leader frame analysis and cross-jurisdiction arguments
description: How we show pros and cons by Boydstun policy frame, attribute recorded arguments to sitting officials only, link officials in other jurisdictions using similar arguments, and build aggregate leader and question profiles at zero LLM spend first (#5938).
sidebar_label: Leader frame analysis
---

# Leader frame analysis and cross-jurisdiction arguments

Issues: [#5938](https://github.com/getcommunityone/open-navigator/issues/5938) (this design + Tier 0 API & UI),
[#5939](https://github.com/getcommunityone/open-navigator/issues/5939) (Reels & Topic Browser drill-down),
[#5940](https://github.com/getcommunityone/open-navigator/issues/5940) (Tier 1 zero-cost local-embedding matcher for official turns).
Related docs: [Frame analysis in everyday words](./frame-analysis.md), [Side reasons](./side-reasons.md),
[Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md), [Officials seen in meetings](./officials-seen-in-meetings.md),
[Reels design](./reels-design.md).

## Why this starts at $0 LLM spend

December 2026 LLM spend already reached the monthly cap (`$201.15` of `$200.00`). Meanwhile, PostgreSQL already holds
substantial structured frame and speaker data we paid for earlier:

- `public.canonical_argument`: **132** recurring pro/con key points across **22** policy questions and **9** Boydstun frames.
- `public.instance_argument`: **675** links tying local decisions to canonical arguments with verbatim excerpts.
- `public.decision_speakers`: **2,159** decisions with extracted speaker slugs (**407** links overlap `instance_argument`,
  spanning **73** places and **26** cross-jurisdiction canonical arguments).
- `public.person_government`: **92,058** official roster records.
- `bronze.bronze_meeting_pass2_turn`: **1,942,537** timestamped spoken turns from **7,621** named sitting officials across
  **3,251** meetings (for Tier 1 below).
- `dbt_project/seeds/policy_frame.csv`: **15** Boydstun frames with everyday plain-words labels (`api/policy_frames.py`
  mirrors these labels verbatim so serving never depends on the `seeds` schema).

## Three-tier roadmap

| Tier | Cost | Source | Status |
| --- | --- | --- | --- |
| **Tier 0** | **$0** | Existing `canonical_argument`, `instance_argument`, `question_instance`, `decision_speakers`, `event_decision`, and `person_government` resolved via `api/reel_officials.py` | **#5938 (this PR)** |
| **Tier 1** | **$0 API** | Local embedding matcher (`#5940`, `python -m llm.policy_questions.match_official_frames`, `all-MiniLM-L6-v2` — blind check-set precision **85.7%** exact reason / **100.0%** side at `score>=0.35, margin>=0.08`) mapping `bronze_meeting_pass2_turn` (`role = 'official'`) onto the 196 Boydstun-framed `topic_question_reason` definitions into `bronze.bronze_official_turn_reason_match` → `public.leader_question_argument` | **#5940 (implemented)** |
| **Tier 2** | Pennies | Optional precision verification via free daily Gemini keys or Jev on only the shortlisted official turns matched in Tier 1 | Future (requires owner spend approval) |

## API contracts (#5938)

All three endpoints live in `api/routes/policy_questions.py`, are traced with OpenTelemetry spans, redact personal info
via `redact_response(..., _FRAME_REDACT_FIELDS)`, and drop any excerpt or headline matching `api.content_safety.is_unsafe_speech`.
Official attribution restricts `competing_views` strictly to the `held_by` list matching `instance_argument.source_view`
(`dominant_view.held_by` for `dominant`, `counter_views[].held_by` for `counter`), never flattening opposite-view speakers
or `decision_speakers`-only slugs onto a side-specific argument. Decisions are grouped by `(place, meeting)` before calling
`api/reel_officials.officials_in_meeting(...)`.

### `GET /api/policy-question/{question_id}/frame-profile`
Aggregate Pro vs Con breakdown across Boydstun frames (`everyday_frame` shown first, research `frame_id` / `frame_label`
available behind labels). Returns `QuestionFrameProfileOut`:
- `question_id`, `canonical_text`, `total_arguments`, `total_places`, `neutral_note`
- `frames[]`: `frame_id`, `frame_label`, `everyday_frame`, `pro_arguments`, `con_arguments`, `pro_members`, `con_members`, `places_count`

### `GET /api/policy-question/{question_id}/arguments/{argument_id}/leaders`
Drill-down for a single canonical argument (`404` if not found). Returns `ArgumentLeadersOut`:
- `argument_id`, `question_id`, `stance`, `label`, `summary`, `frame_id`, `frame_label`, `everyday_frame`
- `leaders[]`: sitting officials resolved strictly via `api/reel_officials.officials_in_meeting(...)` against that
  jurisdiction's `person_government` roster (`office IN ('government','county','school_board') AND coalesce(is_current, true)`),
  with `person_id` only when uniquely roster-confirmed, plus `name`, `role`, `heard`, `jurisdiction_name`, `state_code`,
  `source_id`, `headline`, `outcome_family`, `occurred_at`, `verbatim_excerpt`
- `similar_arguments[]`: up to 6 other `canonical_argument` rows sharing the same `frame_id` and `stance` on other
  questions (links to `/policy-question/{question_id}`)

### `GET /api/policy-question/leaders/{person_id}/frame-profile`
Aggregate frame profile for a sitting official (`404` if `person_id` is absent from `person_government`). Matches only
decisions where `officials_in_meeting(...)` returns a roster-confirmed (`not heard`) official matching `person.full_name`.
Returns `LeaderFrameProfileOut`:
- `person_id`, `name`, `title`, `jurisdiction`, `state_code`, `neutral_note`
- `frame_totals[]`: `frame_id`, `frame_label`, `everyday_frame`, `pro_count`, `con_count`
- `arguments[]`: `question_id`, `question_text`, `argument_id`, `stance`, `label`, `frame_id`, `frame_label`, `everyday_frame`, `verbatim_excerpt`, `occurred_at`, `outcome_family`, `headline`
- `similar_leaders[]`: up to 20 roster-confirmed officials from **other jurisdictions** who appeared on the exact same `argument_id`

## Four UI surfaces

1. **Policy Question page (`/policy-question/:questionId`) — #5938:** `QuestionFrameProfile` above the Pros/Cons grid,
   plus expandable `ArgumentLeadersPanel` inside each `ArgumentCard`.
2. **Official Profile (`/person/:id`) — #5938:** `LeaderFrameProfileSection` for sitting officials (`isOfficialId(id)`),
   rendered only when the official has confirmed framed arguments on record.
3. **Reels drill-down — #5939:** Topic/Question → Pros & Cons by frame → cross-jurisdiction officials.
4. **Topic Browser — #5939:** Topic → Questions → Leaders vs Residents frame breakdown.

## Nonprofit neutrality, privacy, and content safety

- **501(c)(3) neutrality (#4310):** Record only — never ratings, grades, scorecards, endorsements, or partisan labels.
  Show Pros and Cons together (or note when one side has none on record). Every UI surface shows `NEUTRAL_LINE`.
- **Sitting officials only:** `api/reel_officials.py` keeps only official-office slugs (`mayor`, `council member`,
  `commissioner`, etc.) and excludes private residents and `candidate` roles.
- **No guessed attribution:** A `person_id` link or leader profile attribution requires a unique, roster-confirmed
  match (`not heard`) against `person_government`.
- **Redaction & content safety (#4997):** Verbatim excerpts and headlines pass through `redact_response` and `is_unsafe_speech` before serving.
- **No fabricated data:** Empty lists and explicit empty states when a question or official has no mapped records yet.
- **Reader-facing wording (owner, 2026-12-31, #5958):** Keep the underlying concepts (problem, cause, judgment, fix, and the 15 everyday reason categories), and never show the word `"frame"` or `"frames"` or academic codebook labels to readers. Use everyday plain words instead (for example, `"Why people spoke for and against"`, `"Similar reasons on other questions"`, `"Reasons on the record"`, `"Money and taxes"`).

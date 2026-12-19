---
title: Read meetings each official spoke in
description: Rules-only matcher linking official speaker turns to body_membership rosters, the 20-meeting minimum for shares, and known limits.
---

# Read meetings each official spoke in (#4677)

Issue: [#4677](https://github.com/getcommunityone/open-navigator/issues/4677) (Story `CORE-4.1`). Related:
[Governing bodies, members and roles](governing-bodies.md), [People in meetings](people-claim-and-privacy.md), and
[Privacy and data ethics](privacy-and-data-ethics.md).

## What it answers

On the town page's "Who governs" official cards (`MemberCards`), each member of a rostered body shows a plain count of
how many read meetings of that body had at least one official turn matched to them:

> Spoke in 41 of 73 meetings we've read

This is a **plain record count**, never a rating, score, or ranking. Committees with no `body_membership` roster show
nothing new (members are never inferred from speakers).

## Rules-only matcher (`int_meeting_turn_roster_match`)

`dbt_project/models/intermediate/int_meeting_turn_roster_match.sql` runs **no model, no paid call, and no voiceprint**.
It reads `staging.stg_meeting_pass2_turn` for the latest passed read of each meeting (`stg_meeting_pass2`,
`is_latest_passed`), joined to `meeting_reading` for the meeting's own `jurisdiction_id`.

### Privacy guards (before matching)

- Excludes every flagged turn and its speaker's unbroken run (and every turn of a flagged non-official/non-staff
  speaker), matching `meeting_reading_turn.sql`.
- Excludes every turn of a speaker with role `student`.
- Never matches `public` (resident) turns. Residents stay `"First L."` and are never linked to a roster.
- Matches only `body_membership` rows for the meeting's own `jurisdiction_id`.
- Strips generational suffixes (`Jr.`, `Sr.`, `II`, `III`, `IV`, `V`) before taking the surname, ignores surnames
  shorter than 3 letters, and **leaves ambiguous surnames unmatched** (only surnames mapping to one distinct person in
  that government qualify).

### Match rules (in precedence order)

1. **`self_intro`** — An official turn says `"my name is / I am / I'm / this is <title> <surname>"`.
2. **`roll_call`** — The preceding official/staff turn ends with `<title> <surname>` (explicitly rejecting
   `"by <title> <surname>"` so `"moved and second by Ms. X"` never falsely matches), and the immediately following
   official/staff turn from a different `speaker_label` is a short roll-call reply (`here`, `present`, `aye`, `yea`,
   `yes`, `nay`, `no`, `abstain`, `pass`, `i am`).
3. **`chair_call`** — The preceding official/staff turn uses a recognition/handoff phrase (`recognize`, `turn it over
   to`, `hear from`, `call on`, `go to`, `yield to`, `back to`, `floor is yours`, `questions from/for`, `comments from`,
   `starting with`, `beginning with`, `let's go to`) + `<title> <surname>`, or ends directly with `<title> <surname>?`,
   and the next official turn has a different `speaker_label`. (`motion by` / `second by` are intentionally excluded.)
4. **`roster_speaker_name`** — Pass 2's heard `speaker_name` on an official turn matches a unique roster surname (and
   the first name, when heard), excluding turns whose text starts with `<title> <surname>[,:]` (such as a clerk reading
   `"Councilman Faile, approval of..."`).

Grain: one row per `(video_id, turn_no)` matched, with canonical `body_membership_id` (preferring `is_current`, then
leadership role rank), `match_rule`, and a short `evidence_text` (max 200 chars).

## Aggregate mart (`body_member_speaking`)

`dbt_project/models/marts/body_member_speaking.sql` (contract enforced):

- **Grain / PK:** `(governing_body_id, body_membership_id)`
- **FKs:** `body_membership_id` → `body_membership`, `jurisdiction_id` → `jurisdictions`
- **Columns:** `governing_body_id`, `body_membership_id`, `jurisdiction_id`, `member_name`, `role_title`,
  `meetings_read`, `meetings_spoke`, `share_spoke`
- **Two-role members:** Matched turns are keyed by `coalesce(person_id, lower(trim(member_name)))` within the body so a
  member holding two rows (e.g., City Councilor and President Pro Tempore) shows the same count on both rows.
- **20-meeting minimum:** `share_spoke` is `null` whenever `meetings_read < 20` (`CLAUDE.md`, "Trends Are Shares").
  The UI helper `speakingLine` (`web_app/src/lib/governingBodies.ts`) also hides the line and info button below 20 read
  meetings.

## API and UI

- `GET /api/jurisdictions/{id}/bodies` and `GET /api/bodies/{id}` (`api/routes/governing_bodies.py`) return optional
  `members[].meetings_read` and `members[].meetings_spoke`, falling back to `null` if `public.body_member_speaking` is
  not yet published on the serving copy.
- `MemberCards.tsx` renders `"Spoke in <n> of <m> meetings we've read"` with a `HowCalculated` (`ⓘ`) explanation
  whenever `meetings_read >= 20`.

## Known limits

- **`meeting_body` coverage gap (dev, 2026-12-19):** On the local `dev` warehouse, `meeting_reading_turn` has 73
  Tuscaloosa meetings, but only 9 of those 73 appear in `public.meeting_body` (5 City Council, 2 Zoning Board of
  Adjustment, 1 Finance Committee, 1 Public Safety Committee). Across all 135 jurisdictions, no rostered body reaches
  `meetings_read >= 20` via `meeting_body` yet (highest: Birmingham City Council 12, Auburn 11, Tuscaloosa 5). As
  `meeting_body` catches up with `meeting_reading` and more meetings are read, counts cross the 20-meeting threshold
  automatically.
- **Conservative precision:** Unanchored mentions, bare surnames without a title, ambiguous surnames, and unlabelled
  turns stay unmatched, so `meetings_spoke` is a lower bound on meetings where an official spoke.
- **Tuscaloosa hand-check (read-only prototype, 2026-12-19):** Across 35,254 Tuscaloosa Pass 2 turns, the clerk item-reading
  exclusion and `"by <title> <surname>"` exclusion eliminated the false positives found in early drafts (`UVptlBpHego`
  turn 5, `openpublica:6afed4949ae107d1630cd07e` `"moved and second by Mr. Lanier"`). Full post-build 30-turn accuracy
  audit is recorded on [#4677](https://github.com/getcommunityone/open-navigator/issues/4677) once `body_member_speaking`
  builds on `dev`.

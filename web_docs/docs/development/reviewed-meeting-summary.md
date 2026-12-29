---
title: Reviewed meeting summaries
sidebar_label: Reviewed meeting summaries
---

# Reviewed meeting summaries

An AI-written meeting summary can say the opposite of what happened. The seed
`dbt_project/seeds/reviewed_meeting_summary.csv` holds the corrections a person has checked (issue 5465).

## When to add a row

Add one only when a person has read the transcript and the summary says the opposite of the record. Change only the
wrong words.

## How the first two were found

On 2026-12-28 a word screen looked at meetings with one decision: the decision's outcome says failed or denied while
the summary has only words for passing. It flagged 22 of 1,359 such meetings. A person read all 22, and one was a real
contradiction (Beloit). The veto screen found the other (Bellevue).

Word rules can't screen meetings with more than one decision (about 3,000 of the 4,374 meetings that have decisions),
so this is not a count of every wrong summary.

## Columns

| Column | What it holds |
| --- | --- |
| `video_id` | The recording. The key is `video_id` with `wrong_summary_md5` |
| `wrong_summary_md5` | `md5(meeting_summary)` of the text that was reviewed |
| `corrected_summary` | The summary to show |
| `evidence` | The transcript words, and their time in the recording when the transcript has times |
| `issue` | GitHub issue number |
| `reviewed_on` | Date of the review |

## Why the md5 guard

`event_meeting` is append-only, so a post-hook (`apply_reviewed_meeting_summary`) rewrites the row. It does so only
while the row still holds the reviewed text. If a later read replaces the summary, the correction no longer applies
and never overwrites the new text. If that later text is wrong too, add a second row for the same recording.

The row keeps the name of the AI model that wrote the summary. This seed is the record that a person changed it.

## How to apply it

Run the three commands from `dbt_project/`, through the build guard:

```bash
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- seed --select reviewed_meeting_summary
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- run --select event_meeting
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- test --select reviewed_meeting_summary event_meeting
```

`meeting_browse` uses the summary as the meeting title when a meeting has no body name. Rebuild it if the corrected
meeting is one of those.

## Tests

- `assert_reviewed_meeting_summary_applied_5465`: no served meeting still holds a reviewed wrong summary.
- `assert_veto_summary_matches_decision_5465`: no summary says a veto stayed while its decision says it was
  overridden, or the reverse. It is a word screen, so it catches only a flat contradiction in those words. In each
  text, "the veto stayed" wins over "override": "the motion to override the veto failed" names the motion and then
  says it failed.

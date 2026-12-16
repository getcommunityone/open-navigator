---
title: Golden meetings
description: The hand-checked meetings that score a meeting-analysis prompt or model change, their file format, and the scoring command.
---

# Golden meetings

Issue: [#446](https://github.com/getcommunityone/open-navigator/issues/446) (from the context-engineering gaps, #425,
principle 6: version and test it). Today a prompt or model change is judged by reading outputs. A fixed set of
hand-checked meetings turns that into a score. Jev's skip threshold (#424) needs the same set.

## The command

```bash
python -m llm.eval.score_golden --analyses <run folder> [--golden <folder>] [--json]
```

`--analyses` is a folder of Part 1 analyses (`<meeting_id>.json`, the JSON that `prompts/policy_analysis_part_1.md`
asks for), each with an optional `<meeting_id>.meta.json`. The command prints the prompt version(s) the run used
(`llm.prompt_version`, `name@sha12`; #427) and five scores. It only reads files and never calls a model.

| Score | What it counts |
|---|---|
| Decision recall | Of the checked decisions, the share the analysis found. A checked decision counts as found when one `decisions[]` or `uncontested_items[]` row has all of its `match` words, as whole words, in its `headline`, `decision_statement` or `one_line_summary` (case-insensitive). |
| Quote verbatim-match rate | Of the analysis's quotes (every `quote` and `stance_evidence`), the share found word for word in the meeting's transcript, ignoring case, punctuation and spacing. Without a transcript file, the checked `quotes` list is used instead. |
| Amount accuracy | Of the checked dollar amounts, the share the analysis has in `financial_items[].amount`, within one cent. |
| Speaker recall | Of the checked speakers, the share named in `people[].full_name`. A checked `First L.` matches a full name with that first name and initial. |
| Schema conformity | The share of analyses that parse and have `meeting` (object) and `people`, `public_participation`, `financial_items`, `uncontested_items`, `decisions` (lists). |

A golden meeting with no analysis in the run scores zero, and the command lists it. Analyses with no golden file are
left out and only counted.

## File format

One file per meeting in `packages/llm/src/llm/eval/golden/`, named `<meeting_id>.json` (the warehouse meeting id),
with an optional `<meeting_id>.transcript.txt` next to it:

```json
{
  "meeting_id": "<warehouse meeting id>",
  "source_url": "<the recording or transcript checked>",
  "state_code": "AL",
  "meeting_type": "city council",
  "checked_by": "<who checked it>",
  "checked_on": "YYYY-MM-DD",
  "decisions": [{"key": "<short id>", "match": ["<word>", "<word>"]}],
  "quotes": ["<a verbatim quote, checked against the recording>"],
  "amounts": [258559.25],
  "speakers": ["<officials by full name; residents as First L.>"]
}
```

- **Only real meetings, checked by a person** against the recording or transcript. Never a made-up example. A test
  refuses a golden file without `checked_by`, `checked_on` and `source_url`. The scorer's own tests build synthetic
  meetings in a temporary folder.
- **Privacy** (`AGENTS.md`): residents are `First L.`. No minors, no sensitive traits.
- **Spread**: aim for 30 to 50 meetings across states and meeting types (city council, county commission, school board,
  planning and zoning), with untimed and timed transcripts.
- Pick `match` words that any correct headline would use (the address, the ordinance number), not the model's
  wording.

## Status

Built (#446, first slice, cloud worker 8, 2026-12-16): the scorer and its tests
(`packages/llm/tests/test_score_golden_446.py`). The golden folder is empty: the meetings have to be chosen from the
warehouse and checked against their recordings by a person.

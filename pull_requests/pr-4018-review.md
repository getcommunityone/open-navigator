---
pr: 4018
branch: feat/3396-meeting-label-dbt
title: "feat(llm): load the meeting-wide speaker label and count by it"
author: claude (cloud worker 6, round 5)
reviewed_at: 2026-12-16
reviewer: claude (self-review against the rubric, findings verified with tests and dbt compile)
verdict: approve-with-nits
---

# PR Review: feat(llm): load the meeting-wide speaker label and count by it

## Summary
Refs #3396. The loader puts the text-cue speaker map's meeting-wide label on each bronze turn, and dbt carries it to
the turn and side marts and into two speaker counts. It parses and compiles; contracts are regenerated. It changes
dbt models, so it is held for the owner's rebuild (label `hold: dbt rebuild`) rather than merged by the agent.
Verdict: approve-with-nits.

## Scope of Change
- Areas touched: packages/llm (loader + test), dbt (staging, two marts, two count marts, schema yml, one ODCS contract), web_docs
- Range reviewed: `origin/main...feat/3396-meeting-label-dbt`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none; null where no map exists.
- Personal data: no names are added to any served column; the label is `S1`, `S2`… The map is built from names heard and roles only, and no voiceprint or audio is involved (AGENTS.md, voice fingerprints rule).
- Destructive data changes: an additive `ADD COLUMN IF NOT EXISTS`; no drop, no delete.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Order matters on the owner's machine: a dbt rebuild of `stg_meeting_pass2_turn` before `load_pass2` has run once would fail on the missing bronze column. The PR body and the doc say to run the loader first.
### Found and fixed before the first load (16 Dec 2026)
- The loader looked for `<stem>.speakers.json` beside the file Pass 2 read, which is the `-snapped.txt` copy, so it found
  none of the 252 saved maps and every label would have been null. It now works the labels out from the text (equal to
  all 252 saved maps). 622 read transcripts: 15,588 slice labels, 162 joined to an earlier one; the 20 joined groups
  checked by eye all had the same name in both slices.
- All 1,311 sides name their turn's own speaker, so no count mixes the two kinds of label.

- `assert_topic_place_reading_no_double_count_openpublica` still counted by slice label, so it failed on the first
  rebuild for Jasper, Indiana (5 against, 6 expected): one resident spoke in two slices. The check now counts the same
  way as the model.

### 🔵 Nits / suggestions (Minor)
- The reason marts still count by slice label (listed as remaining on the issue).

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| dbt for transformations; Python only loads | ✅ |
| Contracts enforced; schema yml and ODCS updated | ✅ |
| dbt DAG checked before the change | ✅ (`dbt ls --select stg_meeting_pass2_turn+`) |
| Privacy: no biometrics | ✅ |
| dbt change → held for owner rebuild | ✅ |

## Test Coverage
`packages/llm/tests/test_load_pass2_meeting_label_3396.py`: 3 passed. `dbt parse` clean; `dbt compile` of the five changed models clean on an empty local Postgres.

## Verdict
approve-with-nits

---
verdict: approve-with-nits
pr: 4470
issue: 3064
---

# PR #4470 review

## Verdict

`approve-with-nits` — the offline slice for #3064 is correct and tested; remaining Done-when items need a warehouse run and are called out in the PR.

## What this does

Extends `ingestion.youtube.speaker_intros` so Open Publica transcripts are scanned under `video_id = openpublica:<meeting_id>`, matching home/data-center quote keys. `--story-passages` includes those meetings. Docs updated. Unit tests cover the prefix and chair/resident patterns.

## Checks

- [x] Conventional commit + `cursor/…-c8ad` branch (conventions cherry-pick present)
- [x] `Refs #3064` (partial; warehouse/report/YouTube twin still open)
- [x] No paid model; free regex intros only (AGENTS.md)
- [x] Residents stay for dbt "First L." path; bronze still holds tokens
- [x] `pytest packages/ingestion/tests/test_speaker_intros.py` — 40 passed locally

## Nits

1. After merge, an operator should run `python -m ingestion.youtube.speaker_intros --story-passages` then rebuild `meeting_speaker_intro+` so served quotes pick up roles/names.
2. The playable-media / YouTube-twin Done-when lines remain for a follow-up PR (called out in the description).

## Blocking

None.

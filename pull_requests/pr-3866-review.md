---
pr: 3866
branch: feat/3396-meeting-speaker-stitch
title: "feat(llm): stitch slice speaker labels into meeting-wide labels from text cues"
author: jcbowyer (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: general-purpose reviewer subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): stitch slice speaker labels into meeting-wide labels from text cues

## Summary
This is the first slice of #3396. A text-cue stitch maps Pass 1's slice-local speaker labels to meeting-wide `S{n}`.
`transcribe` and `restitch` write the map as a sidecar `.speakers.json`. It reads no audio and makes no voice data.
The reviewer reproduced two kinds of wrong merge and found one gap in the paid-run path. All three were fixed in the
second commit, each with a test. One nit remains.

## Scope of Change
- Files changed: 4, plus this review
- Areas touched: packages (llm), web_docs
- Commits:
  - c367730 feat(llm): stitch slice speaker labels into meeting-wide labels from text cues
  - then fix(llm): speaker stitch keeps accented names whole, never merges on "First L.", never stops a paid run
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; must be green before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Nothing is served yet.
- Personal data and privacy: clean.
  - No voiceprint or embedding is made, and no audio library is imported (tested).
  - Residents are matched only within one meeting, by the name already in the record, and nothing new is added
    about them.
- Destructive data changes: none.

## Strengths
- Merging is conservative: never within one slice, never on an ambiguous name, never across official and public.
- The 5-column turn-file format is unchanged, so its existing readers keep working.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All three are fixed and verified:
- `speaker_stitch.py` `person_name` split names on non-ASCII letters.
  - Effect: "José Núñez" and "José Báez" both became `jos/ez` and merged.
  - Fix: the word pattern now takes letters in any script, after NFC normalisation and casefolding.
  - Test: `test_accented_names_stay_whole`.
- A resident's "First L." or a bare first name proved identity.
  - Effect: two "Jane D." residents merged.
  - Fix: `proves_identity` now requires a full name. A bare surname counts only for officials and staff.
  - Test: `test_first_l_or_a_bare_first_name_never_proves_a_resident`.
- `audio_extract.py`: a stitch failure after the paid slices could skip `record_llm_call`.
  - Fix: `_safe_speaker_map` catches the failure and logs a warning.
  - Test: `test_a_failed_speaker_map_never_stops_the_run`.
  - Related: Unicode digits are no longer read as turn times (`test_unicode_digits_are_not_turn_times`).

### 🔵 Nits / suggestions (Minor)
- A surname that is also a title, such as "John Mayor", loses the surname and keeps "john" as the last name.
  - This is safe, because both sides must still match, but it loses information.
  - Fix later: an official addressed only by first name could be matched to the roster instead.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3396-…`, `Refs #3396` (one slice) |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | `llm.gemini.speaker_stitch` is a module with a `python -m` CLI |
| Privacy (voiceprints, residents) | ✅ | Text cues only |
| Docs | ✅ | `meeting-reading-tables.md` |
| Tests | ✅ | 15 tests; `packages/llm/tests` passes |
| Shared libraries | ✅ | `packages/llm/tests` ran |

## Test Coverage
Run locally: 15 stitch tests and the full `packages/llm/tests` suite. Not run: the j4_vXWmIF2o check, because it
needs the owner's saved slices. It is listed as remaining work on the issue.

## Verdict
**approve-with-nits.** Merge once the required checks are green.

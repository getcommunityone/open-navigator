---
pr: 1549
branch: fix/1548-county-comment-colors
title: "fix(data-centers): show county comment cues and official readings"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(data-centers): show county comment cues and official readings

## Summary

The Florida county drill-down was all grey even though the national map colours Florida. The national map reads state-level stance totals, including the #1500 caption fallback. The county map only reads per-government speaker stance, and Florida has none.

This PR serves per-government caption cue counts (`caption_comments`, `caption_for_cues`, `caption_against_cues`) and official meeting readings (`official_*_meetings`) in `counts.by_place`. The county map colours a county by its cues, or marks it "official position recorded", and names both sources in the legend, the note and the data table.

Backend Tests were red on the PR because three existing tests still expected the pre-#1548 row shape. One of them forbade `mostly_supported`/`mixed` anywhere in the lean SQL. Those tests were updated to the new contract in 3ef0f4cf: the public's supported/mixed leans are still never read, and the officials' own readings are read by design.

## Scope of Change

- Files changed: 10 (api, web_app, web_docs, tests)
- Range reviewed: `origin/main...3ef0f4cf` (main merged in at 88257cf0)

## CI Status

| Check | Status |
|---|---|
| Frontend Build, Documentation Build, API Types | passed on the earlier head |
| Backend Tests | failed on the earlier head (stale tests); re-running on 3ef0f4cf |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Every count comes from `data_center_comment` / `data_center_meeting_lean`, and missing counts default to 0. The colours apply only where cues exist; other counties keep meeting-count shading.
- **Personal data and privacy:** clean. Comments flagged `possible_minor` are excluded, and only counts are served, with no names.
- **Destructive data changes:** clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. `StoryCountyMap.tsx`, `CAPTION_COLORS`: these are near-copies of the `BOX_COLORS` for/against hues. If they are meant to read as the same sides, reuse `BOX_COLORS`. If they are meant to be visibly different (caption cues versus counted speakers), make the difference clearer.
2. A county's bands are cues against *all* eligible comments. A county with many comments and one cue reads mostly grey. That is honest, but worth a sentence in the legend note.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1548 has all four parts, plus a dated contract line |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | Same state and filters as the map's meeting set |
| Docs | ✅ | `data-center-comment-level.md`, `data-stories.md` |
| Tests | ✅ | `test_positions_caption_shape.py` plus the updated by-place tests |

## Test Coverage

- `pytest tests/test_api_data_center_meeting_mentions.py`: 20 passed.
- `pytest tests -k "data_center or caption or topic"`: 335 passed.

## Verdict

**approve-with-nits.** Merge once Backend Tests is green on 3ef0f4cf.

---
pr: 5647
branch: feat/5591-clip-ends-captions
title: "fix(reels): hold out clips that start after the recording's words end, and show the words said in a clip"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 8af5739a5f9c18f655f1c4d9da00f7767351e516
verdict: approve-with-nits
---

# PR 5647 review

## Summary
Clips whose start can't be right leave Reels (2,325 to 2,242 on the local warehouse). Details shows the caption lines said in the
clip, and the player opens with YouTube's own captions on.

![Details with the words said in the clip, and the player with its captions](https://github.com/getcommunityone/open-navigator/blob/8af5739a5f9c18f655f1c4d9da00f7767351e516/pull_requests/assets/5647/said-and-captions.png?raw=true)

## Scope of Change
- dbt: `int_recording_last_caption` (new), `decision_clip` with `clip_start_seconds` and two hold-out rules, its contract and its safety test.
- API: `GET /api/reels` reads the new column, and falls back to the window's start until the table is rebuilt.
- Web: `SaidInClip` and `clipWords` in Details; captions asked for in the clip's embed address.
- Docs: the Reels design page and the site guide.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- Some clips still start a minute or more before their item. Moving the start was tried on 30 clips and fell short of the pass
  mark (20 right, 27 needed), so no start moved.
- Where we hold no timed captions, a wrong start under 12 hours can't be found.
- The counts about officials in the design page are from before the hold-out, and say so.

## Neutrality and privacy
- The words are the recording's own captions, marked as machine-made. No summary or verdict is added.
- The API's filter runs first. The page then drops a line that may name a resident, give an address, spell out a surname, or be
  about a child or someone's family, with the lines beside it. Each pattern was found in a real clip, and the half minute before the
  clip is read for an answer that began there.
- Every earlier hold-out stays: school meetings, young people, recordings that aren't meetings, unsafe words.
- Nothing is copied or re-hosted: the video stays in YouTube's privacy-enhanced player, with nothing over it.

## Verification
- `pytest` on the five Reels route files: 161 passed. `vitest` on Reels, the record pages and the embed: 224 passed, 0 failed. `npx tsc --noEmit`: exit 0.
- A browser at 390 and 1440 wide: the words show in Details, the embed carries `cc_load_policy=1` and the captions appear. No page errors.
- The new rules are repeated in the singular dbt test, which reads the captions afresh.

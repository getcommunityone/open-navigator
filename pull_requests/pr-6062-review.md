---
pr: 6062
branch: feat/6055-reel-stills-and-cards
title: "feat(reels): pictures for clips on a city's own portal, and cards in the look of our reels (#6055)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: 73aff7b3341f2178325b2a30853762a3d9843eb2
verdict: approve
---

# PR Review: feat(reels): pictures for clips on a city's own portal, and cards in the look of our reels (#6055)

## Summary

The 24 Reels clips that play from a city's own meeting portal had no picture. One frame is taken from each recording, saved,
and served by clip. Home's Reels cards take the look of our approved two-sided reels. Reviewed by the agent that wrote it.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_reel_still_table.sql`
- `dbt_project/models/marts/_schema_reel_still.yml`
- `dbt_project/models/marts/reel_still.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/platform_nightly.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_platform_nightly_5725.py`
- `packages/ingestion/src/ingestion/meetings/reel_stills.py`
- `packages/ingestion/src/ingestion/meetings/thumbnails.py`
- `packages/ingestion/tests/test_reel_stills_6055.py`
- `tests/test_api_reel_stills_6055.py`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/clipStill.ts`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/meeting-platform-readers.md`
- `web_docs/docs/development/reels-design.md`

## CI Status

The first run's Frontend Build failed on `noAllCaps.test.ts` (#2456): the cards set short headlines in capitals. They are now in
normal case. See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none. Fabricated data: none; the tests' rows are stand-ins. Destructive: none; the bronze table is new, and a run
  that gives no frame never empties one already held.
- Personal data: the frames are of public meetings, as the recording shows them, like the stills YouTube serves. No name, tag or
  voiceprint is made from them. Nothing about the person pictured is stored.
- Fetching: one file at a time, 5 seconds apart, named `open-navigator`; a 401, 403, 429, login or bot check ends the run
  (tested).

## Strengths

- A wrong or missing id never reaches bronze; the route checks the id's form and reads `public.reel_still` only.
- The cut of black bars and the side camera is tested on made-up frames, and was looked at on all 24 real ones.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

- Fixed here: `reel_still` was missing from `publish_public_serving`, so the route would have answered 404 for every clip.
- Fixed here: "Viral" was said twice on a card, in the tag and in the badge.

### 🔵 Nits

- A frame can be a slide, whose words are cut by the card's shape. It is still the clip's own moment.
- A new portal clip has the plain card until the next morning.

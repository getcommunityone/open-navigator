---
pr: 1853
branch: fix/526-county-channels
title: "fix(youtube): move 34 misfiled channels and 181 videos to the government they belong to"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: claude (coordinator review of a seed-only diff); supersedes the automated #648 pass
head_sha: 5dc331c8
verdict: approve-with-nits
---

# PR Review: move 34 misfiled channels and 181 videos to the government they belong to

## Summary
Seed-only change: 215 rows appended to `youtube_channel_attribution_override.csv`, in three groups.
- **10 county channels.** These were filed under the same-named city. Every title of each channel was checked.
- **181 per-video moves** for the county-titled videos of 4 mixed channels.
- **24 channel-level moves** (Covington WA plus 23 from the #1854 `channel_says` scan). Each cites the channel's own
  YouTube description or `.gov` site, verbatim.

Applied locally through the reviewed repair path, and a dry run afterwards shows 0. CI is green.

## Verification
- **County channels:** El Paso 391/399, Jackson 374/380, Macon 116/116 and so on, and 0 titles name the city.
  Lincoln City OR was left alone (8/439).
- **`channel_says` moves:** every evidence string has an ownership phrase or a `.gov`/website host. 6 channels are
  spread over several jurisdictions; in each case the others are the target or its look-alikes (CDP, borough).
  7 weaker suggestions were left for the owner.
- **Before-values:** saved in `~/backups/rebuild_logs/county_channels_before_20261204_all.csv` (1,725 rows) and
  `channel_says_moves_before_20261204.csv` (3,482 rows).

## Scans
Secrets: clean. Fabricated data: none; the evidence is verbatim. Personal data: none; these are government
channels. Destructive changes: none. Reattribution is reversible.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- Middlesex NJ borough rows on the New Brunswick channel move with it. That's correct for that channel, but if
  Middlesex borough ever gets its own channel, it should be checked.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #526 (open), `Refs #526` |
| No fabricated data | ✅ | |
| dbt for transformations | ✅ | seed + repair macro |

## Verdict
**approve-with-nits.**

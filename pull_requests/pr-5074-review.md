---
pr: 5074
branch: fix/5070-new-brunswick-channel
title: "fix(youtube): file a New Jersey channel's meetings under the town each title names"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: b9b707fda2801cbf5621cf5a92c66ff053b5f74e
verdict: approve-with-nits
---

# PR Review: fix(youtube): file a New Jersey channel's meetings under the town each title names

Read by an independent reviewer, then each finding was checked.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality, destructive changes: nothing found.

## Findings

### 🔴 Blocking (Critical)

None. No duplicate `video_id` in the seed, and every title starts with its place's name.

### 🟡 Should fix (Important)

- Kept on purpose: housing authority and library board meetings are filed under their town. The site already treats both as bodies of a place (`meeting_body_type_label.csv`, `governing_body_title_example.csv`). School districts are separate governments in our places list, so school boards are not.
- Kept on purpose: the right-place check in `assert_recorded_meeting_small_town_4678` no longer ties to the wrong label. In the same test, `wrong_place_remaining` still catches a mislabelled meeting on the wrong place, and `youtube_override_ignored` still catches a reviewed video whose place differs from its review.

### 🔵 Nit (Minor)

- Fixed here: a blank line and mixed line endings in the new seed lines, and two candidate forums that aren't council meetings (1,731 lines became 1,729).

## Verdict

Approve with nits.

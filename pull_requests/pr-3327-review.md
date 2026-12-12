---
pr: 3327
branch: fix/2135-divided-names-who
title: "fix(stories): a divided title names who is divided (#2135)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 1b9c7e60c3facc16bc7268a5ea08a14bd6bb3cbd
verdict: approve
---

# PR Review: fix(stories): a divided title names who is divided (#2135)

## Summary

Automated review (#648) for PR #3327 on `fix/2135-divided-names-who`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/stanceHeadline.test.ts`
- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionDivided.test.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/storyCaptionStrong.test.ts`
- `web_docs/docs/development/story-captions.md`

## CI Status

See the PR checks on `1b9c7e60c3fa`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

- Checked on a local preview of this branch:
  - `/stories/data-centers` reads "America's public and its recorded votes are divided on data centers." (the subtitle says the public was against, and the recorded votes went the other way, so the title no longer contradicts it);
  - `?state=AL` gives "Alabama's public and its recorded votes are divided on data centers.";
  - Compare: Officials on short-term rentals gives "Officials in America mostly want limits on short-term rentals".
- The place blank keeps working with the possessive (#2240). Copy only, no API or data change. Old test wording was updated, not deleted.
- The one deliberate gap (Compare: Public one-sided titles don't name "the public", because the ⓘ already does) is written in the PR body.
- verdict: approve

---
pr: 6104
branch: fix/6101-no-my-block-signed-out
title: "fix(web_app): My block doesn't show when signed out (#6101)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: coordinator (Claude Code), after the automatic scans
head_sha: 40eb812dd1575d250d8f5333d664e7c32bd2880d
verdict: approve
---

# PR Review: fix(web_app): My block doesn't show when signed out (#6101)

## Summary

My block is for signed-in readers only (owner, 2 January 2027). Home drops the tab and reads `/?scope=block` as `/` signed out;
Reels drops the button and no longer reads the account's saved neighborhood from the browser's history. Checked in a browser with a
made-up account: signed in, My block shows; after pressing Sign out it is gone from Home and from Reels, with no reload. Approve.

## Scope of Change

- `web_app/src/components/feed/BlockFeed.test.tsx`
- `web_app/src/components/feed/BlockFeed.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/reels/TownPills.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `40eb812dd157`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.
- The rule is applied where the address and the history step are read, so no view can bring My block back by itself.
- Tests hold each part, and the decision is written in `home-decisions-first.md`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

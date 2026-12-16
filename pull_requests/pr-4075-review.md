---
pr: 4075
branch: feat/3687-loading-kit
title: "feat(web_app): one loading kit, with a spinner card and a moving county outline on maps (#3687)"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (wrote the spinner, the card and the wave; read the rest, which another session wrote)
verdict: approve-with-nits
---

# PR Review: feat(web_app): one loading kit, with a spinner card and a moving county outline on maps (#3687)

## Summary

One shared loading kit replaces the one-off "Loading…" text on the home page, the story maps, the Batch jobs page and the page
loaders. Maps show their outline with a teal wave along the lines, and a circular spinner in a white card. It works on desktop
and phone in the browser checks. Approve with nits.

## Scope of Change

- Areas touched: web_app (loading kit, home, stories, admin, community page), web_docs
- Range reviewed: `origin/main..b29a7580d`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none.
- **Fabricated data:** clean. Placeholders hold no number, and the wave colours borders, never a region. Tests cover both.
- **Personal data:** none.
- **Destructive changes:** none.

## Strengths

- One spinner, one line and one spoken status per page, however many boxes are loading.
- Nothing moves under reduced motion, checked in a browser.
- "Not enough recorded meetings" no longer shows before the counts are in.
- A guard test stops new one-off loaders.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The room held above the home map is measured by hand, so a change to the map's controls needs a new measurement.
  `loading-states.check.mjs --arrive` catches it, but CI doesn't run it.
- The news list on a story still says "Loading news…" in its own style. It is in batch 2.

## Repo-Rule Compliance

- Issue first, branch name, docs in the same PR: yes. `Refs`, not `Closes`: the remaining screens stay under #3687.
- UX, simple first: one motion and one line at a time.

## Test Coverage

3,139 page tests passed before the last merge of `main`; the 47 tests around the conflict and the type check passed after it. Browser
checks passed on the home page, Georgia and the data centers story. The Batch jobs loading screen was looked at on desktop.
No screen reader was used.

## Verdict

Approve with nits.

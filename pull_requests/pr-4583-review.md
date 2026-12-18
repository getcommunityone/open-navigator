---
pr: 4583
branch: fix/4568-stories-visual-release-review
title: "fix(stories): red cards name conditions, Next and Close stop covering content, strips show more is there (#4568)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: subagent (general-purpose, frontend brief) and coordinator (Claude Code cloud session)
verdict: approve-with-nits
---

# PR Review: fix(stories): red cards name conditions, Next and Close stop covering content, strips show more is there (#4568)

## Summary

Red cards now read "opposed or conditions", the reduced-motion story leaves room for the Next bar, Close shows only on
sub-pages (two or more path segments, never a story), and the three horizontal strips fade at an edge when more is
there. Five of the six "Done when" lines are met as written. The sixth (Close over the footer) is met another way:
the footer gets 72px of space at its bottom instead of Close hiding while the footer is in view, for a reason the PR
writes down (on a short page the footer is always in view, so hiding Close would leave only Escape). That change is now
recorded on issue #4568 as a dated line. No blocking findings. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 17 (+229 / -14, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - f532a4e fix(stories): red cards name conditions, Next and Close stop covering content, strips show more is there (#4568)
  - 2033f72 Merge remote-tracking branch 'origin/main' (branch was behind)
- Range reviewed: `origin/main..fix/4568-stories-visual-release-review`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass on f532a4e; re-run on the new head |
| Documentation Build | pass on f532a4e; re-run on the new head |
| Backend Tests | pass on f532a4e; re-run on the new head |
| API Types | pass on f532a4e; re-run on the new head |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean; wording, CSS and a hook, no numbers.
- Personal data / privacy: clean; nothing stored or logged.
- Nonprofit and neutral: clean. "opposed or conditions" is more measured than "opposed" and matches the legend.
- Destructive or bulky data changes: none.

## Strengths

- The edge fade adds no element; scroll, resize and DOM-change listeners are removed on unmount and the marks cleared.
- The Close rule is one tested function (`showsPageClose`).
- `map-colour-rule.md` names the card's short words, so the legend and the card stay in step.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. The issue asked for Close to hide while the footer is in view (`PageClose` watching `data-site-footer`); the PR
   adds footer padding instead (`web_app/src/index.css`,
   `main:has([data-testid='page-close-row']) ~ [data-site-footer] { padding-bottom: 72px }`). Traced: the footer is
   the sibling after `<main>` (`Layout.tsx`), its inline style sets no padding, Close is 44px tall and sits 16px plus
   the phone-menu height above the bottom, so at the end of a page Close sits over blank space. Resolved by recording
   the change on issue #4568 (dated line, 2026-12-18). Remaining gap: while the reader scrolls through the footer,
   Close passes over its words for a moment.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/hooks/useScrollEdges.ts`: the effect depends only on `[ref]`, so it binds once on mount; fine for the
  three always-rendered strips, silent on a list that appears later.
- `web_app/src/lib/pageClose.ts`: every one-level page (about 60 in `App.tsx`, e.g. `/meetings`, `/policy-map`) loses
  Close, not only the five the issue names; this follows the issue's rule.
- No test checks that Escape closes (that code is unchanged).
- "mostly opposed or conditions in 6" is accurate but a little clumsy.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4568-…`, `Closes #4568`, issue has the four parts; contract change recorded on the issue |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| UX: simple first | Yes | no element added for the fade |
| Docs | Yes | `site-look-and-navigation.md`, `map-colour-rule.md` |
| Tests | Yes | every behaviour change has a test |

## Test Coverage

Run locally: the 6 related vitest files (38 tests) passed and `npx tsc --noEmit` was clean on the branch; full
`npx vitest run` in `web_app` on the branch after merging `main` passed (470 files, 3,716 tests).

## Verdict

approve-with-nits. Merge once the required checks pass on the new head.

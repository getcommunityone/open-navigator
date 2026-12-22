---
pr: 4675
branch: feat/4674-school-district-opt-in
title: "feat(lookup): make the school district choice an opt-in checkbox (#4674)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: subagent (read-only frontend-specialist) and coordinator; replaces the CI bot's review of 222ea07b5
verdict: approve-with-nits
---

# PR Review: feat(lookup): make the school district choice an opt-in checkbox (#4674)

## Summary
When a ZIP splits school districts, the place picker (`AddressLookup`) now hides the school district question behind an
unticked "Also choose my school district" box. The town alone, then Find My Community, saves the place with no
`school_board`. Ticking the box shows the question, and the place saves once both are answered. The home page's Find my
town and the Who governs page pass no `onWantSchool`, so they never show the box. Docs are updated in
`zip-lookup-by-boundary.md`.

## Scans
- Secrets: none.
- Fabricated data in a served path: none. Shares are the API's real `population_share`; nothing is invented.
- Personal data: none. The ZIP is used for the request only, as before.
- Destructive data changes: none. Frontend and docs only.

## Findings

### 🔴 Blocking
None.

### 🟠 Important
- **Fixed in this PR: the picker's save decision had no test.** The first commit tested static markup and the required
  rules, not whether answering a question saves at once or waits for the button. The decision now lives in
  `savesOnAnswer` and `keepsSchoolDistrict` (`web_app/src/utils/zipLookup.ts`), which `AddressLookup` calls. A test
  covers the unticked box (no save on answer, no school district kept), the ticked box (saves once both are answered),
  and a ZIP with no school split (saves on the town answer, keeps a resolved district, as before).

### 🟡 Nits
- Fixed: the box now has `aria-controls` and `aria-expanded` for the school question it reveals.
- Not fixed: no interaction test drives `AddressLookup` with clicks. The repo's component tests render static markup
  only, with no testing-library. The browser check under Checks covers the flow by hand.

## Checks
- Vitest: 36 passed across `ZipSplitQuestions`, `AddressLookup`, `findMyTown`, `FindMyTown` and `WhoGovernsPage`.
- `tsc --noEmit` is clean. ESLint on the touched files reports only the file's existing `any` types, none of them on
  changed lines.
- In the browser, on the worktree dev server against the local API, ZIP 35406:
  - the box is unticked and the school question hidden;
  - ticking the box shows both districts with their real shares (86% and 14%);
  - unticking and choosing Tuscaloosa enables Find My Community, which opens Tuscaloosa.
- CI: see the PR's checks on the head commit.

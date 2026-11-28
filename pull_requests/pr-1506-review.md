---
pr: 1506
branch: fix/1501-story-overview-paint
title: "fix(stories): keep the painted screen on the one the progress bar names"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: coordinator
verdict: approve
---

# PR Review: fix(stories): keep the painted screen on the one the progress bar names

## Summary

The story bar and `?screen=` already name Overview after #1367 and #1463. A ScrollTrigger refresh during the opening settle can move the scroll onto a later figure, and `onActive` ignores that report until the reader moves, so the bar stays on Overview while Sites (FIG. 04) is what is painted. This reads the landing position from the pin spacer and puts the scroll back onto the named screen until the reader moves. The story scroll check now fails when the bar and the pinned screen disagree. Verdict is approve.

## Scope of Change

- Files changed: 3 (+66 / -2)
- Areas touched: web_app
- Commits: `696366c1` fix(stories): keep the painted screen on the one the progress bar names
- Range reviewed: `origin/main..HEAD` (`13f71ebe..696366c1`)

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet (PR just opened) |
| Documentation Build | not reported yet |
| Backend Tests | not reported yet |
| API Types | not reported yet |
| PR conventions | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean. No keys, tokens, or credentialed URLs.
- Fabricated data in a served path: clean. No new numbers shown to a reader.
- Personal data: clean. No identities, addresses, or private records.
- Privacy and data ethics: clean. No scraping, contact, or sensitive-trait changes.
- Destructive or bulky data changes: clean. No cache, warehouse, or branch deletion.

## Strengths

- The hold is taken from the pin spacer, which stays in document flow while the screen itself is `position: fixed`.
- The correction stops on the first pointer, wheel, key, or touch, so it does not fight a reader who has started moving.
- The scroll check now reads the spacer in view, which is the gap that let #1463 pass while FIG. 04 stayed on screen.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/1501-story-overview-paint`. PR says `Closes #1501`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | yes | `fix(stories): ...` |
| No fabricated data | yes | |
| New Python in `packages/` | yes | No Python added. |
| dbt for transformations | yes | No warehouse change. |
| Naming | yes | |
| Keys | yes | |
| Calendar years | yes | |
| Scope label matches filter | yes | Place scope is unchanged. |
| Match evidence on filtered tiles | yes | |
| Docs | yes | Restores the documented Overview landing. No new page. |
| Telemetry and logging | yes | |
| Tests | yes | `story-scroll.check.mjs` asserts the visible screen. Playwright on the running app covered Washington overview, a forced jump, and a Sites deep link. |
| Shared libraries | yes | No package change. |

## Test Coverage

Playwright against the running app: `?state=WA&screen=overview` shows Overview; scrolling onto a later figure during settle returns to Overview; `?screen=sites` stays on Sites. `node e2e/story-scroll.check.mjs` passed the Alabama pick and the National broaden, including the new visible-screen assertion. The phone long-scroller case failed because the Guns decided screen has no overflow; that path does not use this landing code. `tsc` was not run in the worktree (no local `node_modules` there). Frontend Build on CI covers it.

## Verdict

approve. Nothing must change before merge.

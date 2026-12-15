---
pr: 3364
branch: fix/1249-story-nav-settle
title: "test(stories): story-nav check presses only once the story has settled, and measures only after it lands (#1249)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (one e2e script, verified by repeated runs)
verdict: approve-with-nits
---

# PR Review: test(stories): story-nav check presses only once the story has settled, and measures only after it lands (#1249)

## Summary
This PR replaces the story-nav check's press-again-after-4s retry with `goTo()`. The new helper waits until both the
live screen and the scroll position are still, then presses toward the target screen. It measures a screen only after
its top has landed in the window. That removes both races seen on 12 Dec 2026: an overshoot ("screen 3 never became
live") and Back measured mid-scroll. The fix is verified with 5 of 5 back-to-back runs, a concurrent pair and the
default paths. It is a test-only change. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 1 (+51 / -10)
- Areas touched: web_app (e2e script only)
- Commits: test(stories): story-nav check presses only once the story has settled, and measures only after it lands (#1249)
- Range reviewed: merge base with `origin/main` to the branch head

## CI Status
| Check | Status |
|---|---|
| Required checks | Read on the head commit before merge (CI does not run this e2e script) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served path).
- Personal data / privacy: clean. The vote POST is still answered in the browser, so nothing is stored.
- Destructive data changes: clean.

## Strengths
- It presses only when the page is truly still, judged on the scroll position as well as the live mark. The first
  attempt, which used the live mark alone, kept restarting the long glide to the last screen. The PR records that.
- ArrowLeft recovers from an overshoot instead of pushing further.
- The timeout message names the screen it is stuck on.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `e2e/story-nav.check.mjs` `landed()`: a screen counts as landed only when its top is within one window height. A
  future screen taller than about two windows, read from the middle, would never count as landed. `goTo` would then
  wait the full 60 s and fail with a clear message. Both stories' 16 screens land today.
- `liveIndex()` is now used only for the timeout message, since `where()` covers it. The two could be merged.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/1249-…`, `Closes #1249`, the issue has its four parts |
| Conventional Commits | Yes | `test(stories): …`, co-author trailer |
| No fabricated data | Yes | |
| Scope label / match evidence | n/a | No app change |
| Docs | n/a | The script's own header and comments describe the behaviour; no governed page covers this check |
| Tests | Yes | The change is the test; verified by repeated runs (below) |

## Test Coverage
All runs on `/stories/data-centers?state=AL` against local Vite and the API:
- before, on `main`: 4 of 5;
- first attempt: failed 4 of 7;
- this PR: 5 of 5 back to back, a concurrent pair 2 of 2, and the default paths (both stories) in one run.

## Verdict
approve-with-nits. Nothing has to change before merge.

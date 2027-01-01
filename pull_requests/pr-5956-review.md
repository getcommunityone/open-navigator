---
pr: 5956
issue: 5947
branch: perf/5947-top-pages-caching
title: "perf(api,web_app): optimize My block, top-page caching, and bundle size"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 7ab33fe3c1af44e8025f02721c789ba0cf01f1d9
verdict: approve-with-nits
---

## What I checked

- Two independent readers confirmed 16 findings in the first version, several of them blocking: a name that should be hidden could be stored for 6 hours after a publish, a reader's own list of towns was written to a stored cache, the Reels list could use up every database connection, a table would have gone stale, and 12 tests failed. All are fixed. A third reader re-ran the reproductions and found one more conflict with main, now resolved.
- I then read the whole caching, privacy and nginx diff myself.
- Tests: 494 Python tests over the changed modules, 332 after the last merge of main, and 68 web tests pass. The type check passes. The new tests fail on the old code.
- The API types file is regenerated.

## 🔴 Blocking

None.

## 🟡 Should fix

- The nginx file was checked by reading and by text tests only. Run `nginx -t` in the image before the next deploy.

## Nits

- The near-home decision query stays at about 1.3 seconds. Making `event_place_geocoded` a table needs the owner to release its tag.
- During an API outage, old API answers are now served for five minutes past their time, not for days.
- The new viral strip on Home isn't in the warm-up list, so the first visitor after a publish waits for it.

## Privacy, safety and spending

- A reader's block, ZIP, search words or list of places is never in a stored answer. An answer read before a publish is never stored after it. No paid run, nothing deleted, nothing deployed.

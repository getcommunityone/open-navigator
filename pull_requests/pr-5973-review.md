---
pr: 5973
issue: 5971
branch: fix/5971-unsteady-tests
title: "fix(tests): two tests no longer fail on unrelated changes (#5971)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: dea0b8425c7408568ea932657984f6bfe0cf8624
verdict: approve-with-nits
---

## What I checked

- Read the whole diff: two test files, no site or reader code.
- The due-run tests pin the day to June 15, 2026 in both modules that ask for it, and all pass on December 31, so the reader really uses the pinned day.
- The town test replaces only the three lazily loaded maps. None of its tests looks inside a map.
- 60 Python and 66 web tests pass.

## 🔴 Blocking

None.

## Privacy, safety and spending

- Nothing served changes.

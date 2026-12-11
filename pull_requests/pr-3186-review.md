---
pr: 3186
branch: fix/1351-next-lands-on-next-screen
title: "fix(stories): Next lands on the next screen on tall phone windows (#1351)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 7d3a44d7980457502af5ec0a39b0785a6d1a0b9a
verdict: approve
---

# PR Review: fix(stories): Next lands on the next screen on tall phone windows (#1351)

## Summary

Automated review (#648) for PR #3186 on `fix/1351-next-lands-on-next-screen`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/useStoryScreens.reaim.test.ts`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `7d3a44d79804`.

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

## Coordinator review (overnight loop, 2026-12-11 04:2x CST)

Read the diff. `keepAim` runs a 100 ms interval for at most 1.5 s after a jump and stops as soon as `intent` changes (the reader takes over, or another jump is asked for), so it cannot fight a reader who scrolls. `reaim()` only moves the page when the screen's hold moved more than 2 px from where it was last aimed, or the page came to rest more than 2 px off it, so a jump that lands is left alone. The interval is cleared on unmount. Evidence: reproduced on main at 360x900, 412x915 and 360x740; with the fix every Next step lands in order at all four sizes; stance vitest 474/474; tsc clean. Nit: a reader with reduced motion gets instant re-aims, which is the same behaviour as the initial jump.

Coordinator verdict: approve.

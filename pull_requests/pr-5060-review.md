# PR #5060 review

**PR:** https://github.com/getcommunityone/open-navigator/pull/5060
**Branch:** `perf/1458-hero-map-long-tasks`
**Issue:** Refs #1458
**Reviewed:** 2026-12-21

## Rubric scans
- Secrets: none found in diff.
- Fabricated data in served path: none.
- Personal data exposure: none.
- Destructive data changes: none.

## Findings
None blocking for a progress landing. The PR honestly uses `Refs #1458` because Done-when is unmet.

### Nits
- Place-switch path (HomeShapeMap county remount) still produces the largest long tasks; follow-up on #1458.
- Canvas redraw can still join card React work in one long task; consider deferring paint off the critical card update when continuing #1458.

## Verification noted in PR
- Unit/tsc/build green locally.
- e2e hero-topic-switch: 16 long-task failures (213–824 ms). Map mount contract improved; 100 ms budget not met.

## Verdict
verdict: approve-with-nits

Progress toward #1458 without claiming Done-when. Do not treat merge as closing the issue.

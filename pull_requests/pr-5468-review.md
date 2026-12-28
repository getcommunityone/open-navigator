---
pr: 5468
branch: test/5467-pin-admin-menu-and-routes
title: "test(web_app): pin the admin entry, the route list and a runner for the browser checks (#5467)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: test(web_app): pin the admin entry, the route list and a runner for the browser checks (#5467)

## Summary
The PR adds three tests that hold the route list, the Admin section of Settings and the header's admin-only links, plus
a runner for the 48 browser checks and a docs section. It changes no served code. The first review round found three
places where a test would not have failed when the thing it protects was removed, and one runner bug. All four are fixed
in `e8f32df02` and proven by breaking the code on purpose. Nothing blocks the merge.

## Scope of Change
- Files changed: 6 (+446 / -3, excluding this review file)
- Areas touched: web_app (tests, e2e runner, package.json script), web_docs
- Commits:
  - 7d28ae025 test(web_app): pin the admin entry, the route list and a runner for the browser checks (#5467)
  - bf6e18c74 test(web_app): build the admin page list without a type predicate (#5467)
  - e8f32df02 test(web_app): close three gaps the review found in the keep-list tests and runner (#5467)
  - docs(web_docs): the first run's result (8 of 48 pass) and #5473, added after the review; one paragraph, no code
- Range reviewed: `origin/main...e8f32df02`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass on bf6e18c74; runs again on the head commit |
| Documentation Build (Docusaurus) | pass on bf6e18c74 |
| API Types (OpenAPI -> TypeScript) | pass on bf6e18c74 |
| Backend Tests (Python) | skipped: no Python changed |
| PR conventions (linked issue) | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No served code changes; the only sample values are in test files.
- Personal data and privacy: clean. The Settings test uses `reader@example.org`.
- Nonprofit and neutral: not applicable, no reader-facing words change.
- Destructive or bulky data changes: clean.

## Strengths
- The route test fails in both directions: a route that leaves, and a new route nobody added to the list.
- The Settings test renders the page for an admin, a signed-in reader and a signed-out visitor, so the admin gate is
  tested as behaviour, not as source text.
- The runner starts nothing, runs one check at a time at low priority and exits 2 when no site answers.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All three were found by the reviewer, reproduced, and fixed in `e8f32df02`.

- `web_app/src/App.routes.test.ts` `redirected()`: a redirect counted when its address merely ended with the path, so
  `/design-lab/*` covered `path="*"` and the page-not-found route could be removed unnoticed. Verified: with the route
  removed the old test passed. Fix: the address must equal the path; a new test holds the `*` route. Proven: removing
  the route now fails two tests.
- `App.routes.test.ts` admin pages: the test looked for each admin path anywhere in `App.tsx`. Moving `read-review`
  outside `<Route path="admin">` passed. Fix: only paths inside the admin block count. Proven by moving the route.
- `web_app/e2e/run-checks.mjs` `--timeout`: a missing, zero or non-numeric value became a timer that fired at once, so
  every check read TIMEOUT. Fix: exit 2 with a plain message. Checked for `--timeout`, `--timeout 0` and `--timeout abc`.

### 🔵 Nits / suggestions (Minor)
- `SiteHeader.admin.test.ts`: the Databricks links were only looked for inside the account menu. Fixed in `e8f32df02`:
  the whole header is scanned. Proven by adding a link to the phone menu.
- `run-checks.mjs`: unknown options and an address without `http://` were ignored, and a timed-out check was stopped
  without its browser. Fixed in `e8f32df02`: both exit 2, and each check runs in its own process group. Checked with a
  3 second limit: no browser was left running.
- `run-checks.mjs` is not linted: `npm run lint` covers `src` only, as for every other file in `e2e/`.
- The route list is a snapshot. Each new page adds one line to the test. That is the intent, but it is one more file to
  touch.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #5467 has the four parts; branch and `Closes #5467` match; contract changes are a dated note on the issue |
| Conventional Commits | yes | three commits, co-author trailer |
| No fabricated data | yes | tests and docs only |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | keep-list section in `web_docs/docs/development/new-layout-plan.md` |
| Telemetry and logging | n/a | |
| Tests | yes | 16 tests; each protected thing was removed on purpose and a test failed |
| Shared libraries | n/a | |

## Test Coverage
- Run locally, changed files only: `npx vitest run src/App.routes.test.ts src/components/SiteHeader.admin.test.ts
  src/pages/Settings.admin.test.tsx`: 16 passed. `tsc` on those three files: exit 0.
- Broken on purpose, two rounds: renamed `/reels`, removed and moved the `read-review` admin route, removed the `*`
  route, opened the header's admin block and the Settings Admin tab to every signed-in reader, added a Databricks link to
  the phone menu. Every break failed one or more tests.
- The browser checks' first run on GitHub main's code is recorded on #5467.
- Not run locally: the whole suite, the whole-app type check and the docs build. GitHub runs them.

## Verdict
approve-with-nits. Nothing must change before merge.

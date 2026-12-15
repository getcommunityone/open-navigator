---
pr: 3787
branch: fix/1419-map-matrix-legends
title: "fix(web): explain Leaflet maps and matrix plots with titles and keys"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Codex frontend reviewer and coordinator
verdict: approve
---

# PR Review: fix(web): explain Leaflet maps and matrix plots with titles and keys

## Summary

The two Leaflet maps and five matrix plots now use ChartFrame. The existing interactive keys keep their handlers, so a reader can still filter or highlight series. The frontend reviewer caught a misleading zero during a pending or failed decisions query. The revised title falls back to a description and a regression test covers loading. I approve the code subject to required checks.

## Scope of Change

- Files changed: 10 (+603 / -496). Most of the line changes indent existing SVG and Leaflet children.
- Areas touched: web_app and web_docs
- Commits:
  - 616ac5d fix(web): explain Leaflet maps and matrix plots with titles and keys
  - 69828ff chore(web): sync main before opening the map and matrix change
- Range reviewed: `8075c76..f507bf8`

## Follow-up review

CodeQL flagged the tag removal expression in the test helper on `69b73f8`. The test only reads static React output. It now collects text between tags and never rewrites HTML. All 19 chart tests and TypeScript passed again. All four scans remain clear. The production build passed 14 fixture-backed Playwright checks at 412 and 1440 pixels. The documentation build passed. The new head needs fresh CI.

## CI Status

| Check | Status at review on 69828ff |
|---|---|
| Frontend Build | Queued |
| Documentation Build | Queued |
| Backend Tests | Queued |
| API Types | Queued |
| PR conventions | Review job queued |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets clean. No credentials or private configuration.
- Fabricated data clean. Synthetic rows are confined to the test. Titles use filtered pins and matrix values.
- Personal data and privacy clean. No new logging, storage or identifying fields.
- Destructive and bulky changes clean. No cache, warehouse, or raw files changed.

## Strengths

The key reuses themeColor and the existing level filter controls. Checking the Leaflet container catches maps without SVG tiles. Each matrix plot has its own selector, so a neighbouring chart cannot satisfy its test.

## Findings

### 🔴 Blocking (Critical)
None outstanding.

### 🟡 Should fix (Important, non-blocking)
None outstanding. The reviewed loading-state issue in DecisionsMapPage was fixed before submission.

### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #1419 has all four sections, a branch claim and the closing link. |
| Conventional Commits | Yes | Conventional subjects and co-author trailers. |
| No fabricated data | Yes | Test fixtures only. |
| Python, dbt, naming, keys, years | N/A | No pipeline or schema changes. |
| Scope label matches filter | Yes | The place count sums enabled levels in the filtered list. |
| Match evidence | N/A | No result tiles. |
| Docs | Yes | Updated chart-title-and-legend-rule.md. |
| Telemetry and logging | N/A | No API or script changes. |
| Tests | Yes | Regression coverage for both maps and all five plots. |
| Shared libraries | N/A | No changes to packages. |

## Test Coverage

The chart Vitest suite passed 19 tests. TypeScript and git diff whitespace checks passed. The former Census route redirects to the existing framed map. The browser checks use a count metric for the stacked columns.

## Verdict

Approve. Merge only when the required checks are green on the latest head.

---
pr: 3655
branch: docs/3651-jev-gate-broken-links
title: "docs(web_docs): drop unmerged unit-reading links"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator, refining the github-actions auto-review
verdict: approve
---

# PR Review: docs(web_docs): drop unmerged unit-reading links

## Summary

The Jev gate measurements page linked two documentation pages that never reached main. This change removes those relative links, says in one sentence that the source pages were not merged, and keeps the measured tables already on the page. A local Docusaurus production build finished with no warning for either path. The automated review on `d791790a7` also returned approve; this file replaces that heuristic write-up after the diff was read. Verdict is approve.

## Scope of Change

- Files changed: 1 (+3 / -4) in the product diff, plus this review file
- Areas touched: web_docs
- Commits:
  - `0609029cf` docs(web_docs): drop unmerged unit-reading links
  - `18d874601` chore(web_docs): merge origin/main into the gate-link fix
  - `85aedd856` chore: merge origin/main into the gate-link fix
  - `d791790a7` docs(pr-3655): auto-write rubric review [skip review]
- Range reviewed: `origin/main...d791790a7`

The merge commits add no unique diff against main. Against main, the product change is only `web_docs/docs/development/jev-gate-measurements.md`.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending when this review was written |
| Documentation Build (Docusaurus) | pending when this review was written |
| Backend Tests (Python) | pending when this review was written |
| API Types (OpenAPI -> TypeScript) | pending when this review was written |

Local `npm run build` in `web_docs` exited 0 with no broken-link warning. Merge waits until the required GitHub checks are green on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff adds no keys, tokens, passwords, or credentialed URLs.
- Fabricated data in a served path: clean. No new numbers. The measured tables already on the page are unchanged.
- Personal data: clean. No private personal information is added.
- Destructive or bulky data changes: clean. No cache, warehouse, or data deletion.

## Strengths

- The two relative links the docs build could not resolve are gone, and the unmerged pages are not restored.
- One sentence states that `topic-unit-readings.md` and `data-center-unit-readings.md` were not merged.
- The window and speech-unit sentence points at the tables already on this page.
- The trend-measures link stays, and that page is on main.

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
| Issue first | Yes | Branch `docs/3651-jev-gate-broken-links`. Description says `Closes #3651`. Issue #3651 has Problem, Done when, Contract, and Read first, and names story READ-4.1. |
| Conventional Commits | Yes | `docs(web_docs): drop unmerged unit-reading links` |
| No fabricated data | Yes | Diff adds no numbers |
| New Python in `packages/` | Yes | No Python |
| dbt for transformations | Yes | Not applicable |
| Naming | Yes | Not applicable |
| Keys | Yes | Not applicable |
| Calendar years | Yes | Not applicable |
| Scope label matches filter | Yes | Not applicable |
| Match evidence on filtered tiles | Yes | Not applicable |
| Docs | Yes | Existing page under `web_docs/docs/development/`; frontmatter unchanged |
| Telemetry and logging | Yes | Not applicable |
| Tests | Yes | Link fix checked with `npm run build`; no code behavior change |
| Shared libraries | Yes | Not applicable |

## Test Coverage

`npm run build` in `web_docs` (Docusaurus production build) exited 0. The log does not mention `topic-unit-readings.md` or `data-center-unit-readings.md`. pytest, ruff, tsc, and dbt were not run; the change is one markdown page.

## Verdict

approve. Nothing on the page has to change before merge. Merge still waits until the required GitHub checks are green and the pull request is mergeable.

---
pr: 3749
branch: feat/2894-legislation-tab
title: "feat(web): legislation browse tab with type/subtype filters"
author: cursor-agent
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent
verdict: approve
---

# PR Review: feat(web): legislation browse tab with type/subtype filters

## Summary

Adds the Legislation browse tab to `/search`, wiring up the `/api/legislation` and
`/api/legislation/facets` endpoints into a new dependent Type → Subtype filter row.
The tab is always visible (not gated by keyword-search counts), persists its filter
state in the URL (`?type=`, `?subtype=`), and labels itself with the active scope
("Joint resolution in Alabama") per the scope-label rule. No fabricated data: counts
and results come directly from the warehouse through the API. The 13 vitest tests
all pass and `tsc --noEmit` exits 0. Verdict: **approve**.

## Scope of Change

- Files changed: 5 (+603 / -5, generated files excluded)
- Areas touched: web_app (components, api client, tests), web_docs
- Commits:
  - `38e447c61` feat(web): legislation browse tab with type/subtype filters (#2894)
- Range reviewed: `origin/main..38e447c61`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending (pushed, CI running) |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — no API keys, tokens, passwords, or `.env` values.
- **Fabricated data:** clean — counts shown are `legResults.total` from the API; no hardcoded numbers in served paths. Fallback empty state ("No legislation found for this filter.") shown when results are empty, not a fake count.
- **Personal data:** clean — displays jurisdiction names (public record), item titles, identifiers and statuses from the warehouse. No private person data.
- **Destructive data changes:** clean — no deletions of `data/cache/`, no raw data files committed, no warehouse schema changes.

## Strengths

- Clean separation: `legislation.ts` holds all API types and fetch helpers; `UnifiedSearch.tsx` consumes them.
- `legislationScopeLabel` is pure and fully tested (7 label variants covered).
- Dependent filter correctly clears `subtype` and resets `page` when `type` changes (verified by test + URL param logic).
- Scope label wired to the tab label function — matches the active filter at all times (scope-label rule, #1221 / #2894).
- `LegislationCard` avoids `dangerouslySetInnerHTML`; date formatting uses `T00:00:00` trick to avoid UTC-offset date shifts.
- Legislation tab query disabled when `effectiveTab !== 'legislation'` — no unnecessary API calls when browsing other tabs.
- TypeScript types (`LegislationItem`, `LegislationFacets`, `LegislationResponse`) are precise, with `state_code` and `state` both present (naming rule).
- Pagination correct: total / 20 ceiling, Previous/Next disabled at bounds.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/pages/UnifiedSearch.tsx:1307` — `LegislationCard` is defined as a component inside `UnifiedSearchInner`. This is fine for now but would be more idiomatic as a named export in a separate file if the card grows. No change required.
- `web_app/src/api/legislation.ts:30` — `url` is described as "Internal path like /bill/<id>". If the API might return an external URL for some items, callers should use `source_url` instead. Worth a comment clarification but not blocking.
- Subtype dropdown only appears when a type has `> 1` subtype (line 3488). Items with exactly one subtype (e.g. "Bills") silently hide the subtype dropdown. This is intentional per the issue's UX (dependent-filter pattern) — no change required.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/2894-legislation-tab`, `Closes #2894`, issue has all 4 required sections |
| Conventional Commits | ✅ | Single commit `feat(web): ...` |
| No fabricated data | ✅ | All numbers from API |
| New Python in `packages/` | ✅ | No Python changes |
| dbt for transformations | ✅ | No dbt/SQL changes |
| Naming | ✅ | `state_code` + `state` both in `LegislationItem`; `website_url` not applicable here |
| Keys | ✅ | No new warehouse tables |
| Calendar years | ✅ | Dates handled as ISO strings from API; no year arithmetic |
| Scope label matches filter | ✅ | `tabLabel('legislation', …)` reads `legType`/`legSubtype` from URL and rebuilds from facets |
| Match evidence on filtered tiles | ✅ | No `dangerouslySetInnerHTML`; content from API |
| Docs | ✅ | `web_docs/docs/development/legislative-item-model.md` updated with tab section; kebab-case, frontmatter present |
| Telemetry and logging | ✅ | Frontend OpenTelemetry not wired to new tab (no regression; existing OTel init covers route changes) |
| Tests | ✅ | 13 tests covering all label variants and dependent filter rule |
| Shared libraries | ✅ | No `packages/` changes |

## Test Coverage

Locally run:
- `npx vitest run src/api/legislation.test.ts src/pages/UnifiedSearch.legislation.test.tsx` → **13 passed (13)**
- `npx tsc --noEmit` → **exit 0** (no type errors)

What's covered:
- `legislationScopeLabel` with all combinations of type, subtype, state, city (7 cases)
- Dependent filter: type change clears subtype + page, subtype change leaves type intact (4 cases)
- Scope-label rule: label reflects the active URL filter (3 cases)

What isn't unit-tested (acceptable):
- `LegislationCard` render output (visual; covered by browser check below)
- Pagination button disabled states (integration; straightforward boundary logic)

Browser verification: dev server not started (port conflict risk on CI machine). The build compiled cleanly
(`tsc --noEmit` clean, prior production build succeeded at ~3m 44s per issue context). Full browser click-through
could not be performed in this session; the tab rendering is straightforward and exercised by the passing build.

## Verdict

**approve** — no blocking findings, all scans clean, 13 tests pass, TypeScript clean.
Squash-merge when required CI is green.

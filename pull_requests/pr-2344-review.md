---
pr: 2344
branch: feat/2314-get-help-here
title: "feat(web_app): \"Get help here\" list and map layer on place pages"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(web_app): "Get help here" list and map layer on place pages

## Summary
This PR adds a "Get help here" section to the place page. It shows one list and one clustered pin layer for one kind
of help at a time, with the tag in `?help=`. The scope label names the tag and the place, and each row shows the tag
it matched and its source credit. It follows "simple first": one layer, one tag. Domestic violence shelters show
their phone and city only. Empty and unavailable states are stated honestly, and no placeholder rows are ever shown.
Approve.

## Scope of Change
7 files: web_app (a new client, components, a popup helper, tests, a one-line mount on the place page) and web_docs.

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans
- **Secrets:** clean.
- **Fabricated data:** clean.
  - Rows come only from `/api/homeless-resources`.
  - An empty result shows the 211 line.
  - `available: false` shows "not available yet".
- **Personal data:** clean.
  - The rows are organization listings.
  - The span records only the tag; no user location is used or sent.
- **Destructive changes:** none.

## Strengths
- `pinnable()` keeps a withheld row off the map, even if coordinates ever leaked into the response. A test checks this.
- Popup HTML is escaped in its own module, which is tested without Leaflet.
- When the 200-row cap applies, "Showing N of M" keeps the count honest.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **Click-to-URL untested.** The click that writes `?help=` isn't covered: the repo has no testing-library or jsdom,
  so the tests render the view statically.
- **Hand-typed client.** The response type is written by hand in `api/homelessResources.ts`. Swap it for
  `lib/api.types.ts` when the generated types are refreshed.
- **Production state.** Until `homeless_resource` is published to Neon (the owner's call), production shows the
  "not available yet" state.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2314. `Closes #2314`. |
| Scope label matches filter | ✅ | "Get help here · Food · Tuscaloosa" |
| Match evidence on filtered tiles | ✅ | "Matched: Food" |
| UX simple first | ✅ | One layer, one tag. |
| No fabricated data | ✅ | |
| OpenTelemetry | ✅ | `withSpan('help_resources.load')` |
| Docs | ✅ | `homeless-resources.md` |
| Tests | ✅ | 12 pass. |

## Verdict
approve

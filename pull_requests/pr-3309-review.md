---
pr: 3309
branch: feat/3307-spoke-filter
title: "feat(home): click spoke for / spoke against to filter the map and list those comments (#3307)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5), reviewing a frontend-specialist subagent's implementation
verdict: approve-with-nits
---

# PR Review: feat(home): click spoke for / spoke against to filter the map and list those comments

## Summary
The owner asked for this on 2026-12-11: "48 and 10 should have drilldown and filter the map on right". The two speaker counts are now toggles stored in `?spoke=`.

With a toggle on:
- the map draws only the places where someone spoke that way, in one flat colour;
- the plain words and a chip with ✕ name the filter;
- the hover card steps through that side's public quotes;
- up to five checked quotes appear under the row, with an honest count line.

It reuses the votes and divergence `LayerPaint` path, so the map internals don't change. It reads only fields the reads API already serves. I read the whole diff, re-ran the type-check and tests, and checked it in a headless browser on Alabama. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 9 (+~360 / −37): 7 web_app source files, 1 new test file, 1 doc.
- Areas touched: web_app (home topic map) and web_docs.
- Range reviewed: `origin/main..6dbd77062`.

## CI Status
Required checks were running when this was written; the PR merges only when they're green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
  - Every count comes from the reads API: `public_speakers_*`, the number of areas with speakers, and the number of quotes held.
  - With no quote held, the list says "No quotes checked here yet" rather than inventing any.
  - The count line never implies the list is everyone.
- **Personal data:** clean.
  - Speakers show as `speaker_display`, the "First L." form the hover card already serves.
  - Only `speaker_group === 'public'` quotes are listed. Nothing new about a person is exposed.
- **Destructive changes:** clean.

## Strengths
- **One flat colour.** It doesn't shade by speaker counts, and the ⓘ says why: those counts follow which meetings we've read. This keeps the "Trends are shares" and "Prove every claim" rules.
- **Clean ignore rule.** The parameter is ignored, not cleared, where it means nothing (All questions, votes, divergence, survey), so it comes back with the layer.
- **Atomic scope label.** The chip, the headline, the map and the list all move with the URL parameter (web_app/CLAUDE.md).
- **Thorough tests.** The pure logic is in small exported functions with 18 tests.
- **Numbers card intact.** The KPI rows stay below the list, as the screenshot showed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **`clockOf`** in `questionReads.ts` likely duplicates an existing m:ss helper used by the "Open the meeting at m:ss" links (#3161). A later tidy-up could share one.
- **Full page load.** The list's meeting link is a plain `<a href>`, chosen so the static-markup tests work. A router `Link` would avoid the full page load.
- **Scrolling.** With the list open, the left column is taller, so the hover quote card sits lower. The KPI rows stay, as the rule asks, but on a short screen the reader may need to scroll.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3307-…`, `Closes #3307`, and the issue has the four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | Every figure comes from the reads API |
| Trends are shares | ✅ | No ramp by raw counts; it's a yes/no filter |
| Scope label matches the filter | ✅ | Chip, headline and key from `?spoke=` |
| Home numbers card stays | ✅ | The KPI rows are unchanged and still shown |
| ChartFrame legend names what's drawn | ✅ | `spokeKey` rows only when drawn |
| Docs with the change | ✅ | `map-colour-rule.md` |

## Verification
- `npx tsc --noEmit`: clean.
- `npx vitest run src/components/home src/hooks`: 379 passed, 0 failed.
- Headless browser, `?topic=data-centers&map_state=AL`: clicking "48 spoke against" gave `&spoke=against`, 3 red counties, "People spoke against it in 3 Alabama counties.", and 5 quotes with "5 of the 11 quotes we checked · 48 people spoke against".

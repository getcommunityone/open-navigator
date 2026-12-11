---
pr: 3065
branch: fix/2979-quote-card-date-once
title: "fix(map): quote card shows the meeting date once when the title has it"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent agent review, Claude Opus 5.5)
head_sha: adab1627f3e01bb416171d0acf38d9144eb1d4e9
verdict: approve-with-nits
---

# PR Review: fix(map): quote card shows the meeting date once when the title has it

## Summary
The PR adds `titleHasDate(title, iso)` and `dateBesideTitle(iso, title)` to `quoteCardUtils.ts` and uses them on every
`QuoteCard` line where the meeting's title and the date appear together: the compact/speaker-first line, the full card's
place line above "In the meeting · …", and the #2609 media-meta-quote details. Lines that don't show the title (the full
card's speaker row) keep the date. The issue's example ("Tuscaloosa Projects Committee Meeting - Apr 21, 2026 · Apr 21,
2026") now shows the date once. I traced every `where`, `placeLine`, `leadPlace` and `details` path and probed the regexes
on edge cases. The change does what #2979 asks and nothing else. Tests cover each date form, near misses and missing
inputs, plus a render test on all three card layouts. The verdict is approve-with-nits. The one nit is a sentence in the
docs page.

## Scope of Change
- Files changed: 5 (+105 / -5); the bot's review commit is left out
- Areas touched: web_app, web_docs
- Commits:
  - adab1627f fix(map): quote card shows the meeting date once when the title has it
  - 9936b213f docs(pr-3065): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `8dab56ed0..adab1627f`

## CI Status
Read on `adab1627f` while this review was being written. The bot's commit restarted the runs.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending |
| Documentation Build (Docusaurus) | pending |
| Backend Tests (Python) | pending (no Python touched) |
| API Types (OpenAPI -> TypeScript) | pending (no API touched) |
| PR conventions / review-file writer | pending |
| CodeQL Analyze (actions) | pass |

Re-check that the required checks are green before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The helpers only hide a date the record already supplies. Nothing new
  is invented. When the date or the title is missing, the card works as it did before. The dates and the "9 meetings"
  count are used only in the test files.
- **Personal data / privacy:** clean. The test speaker name is the "Test P." shortened form. No new fields are served.
- **Destructive or bulky data changes:** clean. No data, cache or warehouse changes.

## Strengths
- Both helpers read the date the same way `quoteDate` does (the ISO's first 10 characters, so no timezone drift). The
  hidden date is therefore always the one the card would have shown.
- The matching errs toward keeping the date. Near misses keep it: another day, month or year, `14/21/2026`,
  `4/21/20261`, `11/2/26` against Jan 2, and date ranges like "Apr 21-22, 2026". I checked these with a standalone run
  of the same patterns.
- The change is small. It touches only lines where the title shows. The full card's speaker row, which never shows the
  title, keeps its date. The comments say why.
- The docs page follows the data-stories-changes convention: a dated kebab-case filename, frontmatter, and a link to the
  issue.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None. I checked one risk and dropped it. The new regexes use lookbehind (`(?<!\d)`), the first use of it in served
`web_app` code, and lookbehind needs Safari/iOS 16.4. Vite 8.3.8's default build target is `safari16.4`/`ios16.4`
(`ESBUILD_BASELINE_WIDELY_AVAILABLE_TARGET` in `node_modules/vite/dist/node/chunks/node.js`), and `vite.config.ts` sets
no other target. Every browser the build supports can run these patterns.

### 🔵 Nits / suggestions (Minor)
- `web_docs/docs/guides/data-stories-changes/2026-12-10-2979-quote-card-date-once.md:11`: the list of date forms leaves
  out "Apr. 21 2026" and "2026.04.21". The code matches both (`quoteCardUtils.test.ts` tests them), and the PR body lists
  them. Add them to the page so it matches the code. This isn't blocking.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2979-quote-card-date-once`. The body says `Closes #2979`. #2979 has Problem, Done when, Contract and Read first. Out-of-scope surfaces are named under "Not in this PR". |
| Conventional Commits | Yes | `fix(map): …` with the Co-Authored-By trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | N/A | No data changes |
| Naming | N/A | — |
| Keys | N/A | — |
| Calendar years | N/A | — |
| Scope label matches filter | N/A | No filter or label change |
| Match evidence on filtered tiles | Yes | `highlightSnippet` is unchanged, with no `dangerouslySetInnerHTML` |
| Docs | Yes | New page under `web_docs/docs/guides/data-stories-changes/`, kebab-case, with frontmatter (one nit above) |
| Telemetry and logging | N/A | — |
| Tests | Yes | The render test counts `Apr 21, 2026` in each layout and expects 1. Before the fix, `placeLine`, `where` and `details` added `when` after the title, so the count was 2 and the test would have failed. |
| Shared libraries | N/A | Nothing in `packages/` |

Done-when check (#2979):
- "When the meeting title already contains the meeting's date (in any common written form), the card shows the date
  only once": met. It covers month-name forms (short, full, "Sept", with or without a full stop or ordinal, day-first)
  and numeric M/D/Y, M-D-YY and Y-M-D forms, on all three layouts that show the title.
- "A unit test covers a title with the date and one without": met (`quoteCardUtils.test.ts`, `QuoteCard.test.tsx`).

## Test Coverage
Run locally in `/home/developer/projects/on-2979/web_app`:
- `npx tsc --noEmit`: exit 0.
- `npx vitest run src/components/stance/quoteCardUtils.test.ts src/components/stance/QuoteCard.test.tsx src/components/stance/MapCardSlot.test.tsx src/components/stance/CountyMeetingPager.test.tsx --reporter=json`:
  65 passed, 0 failed.
- `npx vitest run src/components/stance src/components/home --reporter=json`: 675 passed, 0 failed.
- `npx eslint` on the four changed source and test files: 0 errors and 3 warnings. The warnings are react-refresh
  warnings that are already in `QuoteCard.tsx` on `main`.
- A standalone probe of the four regex patterns: "Tuesday, April 21, 2026" matches. "11/2/26" and "1/12/26" against
  2026-01-02 don't. "Apr 21-22, 2026" and a bare "April 21" don't, so those cards keep the date. That is the safe side.

No Python, API or dbt changes, so pytest, ruff and dbt checks don't apply. No live-database tests were needed.

## Verdict
**approve-with-nits.** Nothing blocks the merge. Once the required CI checks are green on the head commit, it can merge.
The docs nit can go in this PR or a later one.

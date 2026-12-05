---
pr: 1773
branch: fix/1760-home-card-one-count
title: "fix(home): the data center card states one count of meetings where officials sided against the public"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(home): the data center card states one count of meetings where officials sided against the public

## Summary

The PR closes #1760. The home page's data center card said one fact twice with two numbers: the map's title summed the
states' rows (22) and the paragraph printed the nation's own figure (23). The reviewer read every caller of the map and
found nothing blocking. It found that the first version fixed the nation only: on a state the title still read the map's
own row, a second source, and the topic story's page was not wired at all. It also found that the old figure showed for
a moment while the facts loaded. All three are fixed on the branch.

## Scope of Change

- Files changed: 9 (+82 / -5) when reviewed, 10 (+101 / -5) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): b32c8f03 (the change), 32bd2d28 (a design page row, taken out
  again when `main` was merged in), then the review's fixes
- Range reviewed by the subagent: `origin/main`..32bd2d28. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx tsc --noEmit` clean; `npx vitest run src/components/home src/utils/chartInsight.test.ts
src/pages` 7 files and 53 tests pass.

In a browser, a dev server of the head commit's code reading the live API, 1440 x 900 and 390 x 844, December 4, 2026:

| Scope | The map's title says | The paragraph says |
|---|---|---|
| The nation | 23 ("U.S. officials sided against the public in 23 meetings on data centers") | 23 |
| Georgia | 11 | 11 |
| Texas, Virginia, Alabama | no such sentence | no such sentence |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The figure is the served `disagreement_meetings` for the scope in effect.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- The nation's figure cannot appear under a state's title, or a state's under the nation's: the figure passed in is the
  one fetched for the scope the map is drawn for, and both follow the same effective scope.
- "The United States" is the only national place string that reaches the sentence, and the map is the only caller that
  passes officials to it.
- A count of 0 gives no officials sentence, so no 0 is stated, and the title starts with "U.S. officials", not a figure.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): fixed on the branch

1. **On a state the title and the paragraph still read two sources.** The title read the state's row of
   `GET /api/data-centers/positions`; the paragraph read the caption facts for the state. The issue asks for one number
   from one source "for the nation and for a state", and the fault that made 22 and 23 could recur for any state.
   **Fixed:** the title reads the facts' figure for the scope in effect, for a state as for the nation
   (`officialsMeetingsFor`, `scopeTotal`). Checked in a browser for four states.
2. **Two callers were not wired.** The topic story's page (`/stories/<topic>`) loads the same facts and still summed the
   rows. **Fixed:** it passes its facts' figure. The candidate topic card has no such facts and keeps the map's own
   rows, which is said in the docs.

### 🔵 Nits / suggestions (Minor)

1. **The old figure showed while the facts loaded** (22, then 23). Fixed: while the page's facts are not loaded the title
   states no such count; it shows another finding and then this one. A title that changes once is the cost of never
   showing a wrong number.
2. **With the facts loaded and no map rows, the national title now states the count.** The figure is real. Left.
3. **No test holds the wiring.** The tests cover the rule and the wording; that the title and the paragraph agree is
   checked in a browser by hand (the table above). Left: a rendered card needs two queries and a map, and the project has
   no DOM test library.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1760-home-card-one-count`; `Closes #1760`; follow-up #1772 for the row that is one short |
| Conventional Commits | Yes | `fix(home): ...` with the co-author trailer |
| No fabricated data | Yes | One served figure, stated once |
| Scope label matches filter | Yes | The figure is fetched for the scope the title names |
| Docs | Yes | `guides/data-stories.md` names the source for the nation and a state, corrected in review; the design page's row goes in with the other December 4 fixes, in one docs change, so the open pull requests don't each edit the same line |
| Tests | Yes | Written first; rewritten first for the review's change and watched failing (4 of 6) |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1760 "Done when":** one number in the title and the paragraph, from one source, for the nation and for a state
(met after the review); two readings never printed as the same fact (met); the national title reads as a sentence (met);
a unit test covers the national wording and the rule (met; the agreement of the two places is checked by hand); the docs
name the source (met).

## Test Coverage

Unit: the rule (the page's figure for its scope, nothing while loading, the rows when the page gives none, never
negative) and the national wording. Browser, by hand: the nation at two sizes and four states. Not covered: the wiring
in a unit test; a topic other than data centers in a browser.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the head
commit.

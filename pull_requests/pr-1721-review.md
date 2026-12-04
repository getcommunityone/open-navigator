---
pr: 1721
branch: docs/1720-usability-design-status
title: "docs(web_docs): the usability design page lists the outside reviews, what is built and what is open"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: docs(web_docs): the usability design page lists the outside reviews, what is built and what is open

## Summary

The PR brings the usability design page up to date: the five outside reviews (#1689), which rules are built and by
which pull request, what is left in order, and the decisions waiting on the owner. The facts on the page hold up
against GitHub and the code. The first commit missed two lines of #1720's "Done when": there was no table from each
finding to its issue and state, and rule 2 had no status. Both are fixed on the branch, with three wording points.

## Scope of Change

- Files changed: 1, plus this review file
- Areas touched: web_docs
- Commits:
  - fed7dcab docs(web_docs): the usability design page lists the outside reviews, what is built and what is open
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..fed7dcab

## CI Status

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

The docs build was not run locally; the CI check covers it.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Documentation only. Its figures match their sources: 20 meetings and 70%
  (`STRONG_MIN_MEETINGS`, `STRONG_MIN_SHARE`), 283 of 341 and 17 of 18 (`story-captions.md`), 52 of 283 (a measured
  comment on #1717), the review ratings (#1689).
- Personal data, privacy and data ethics: clean. No person is named.
- Destructive or bulky data changes: clean.

## Strengths

- Every pull request and issue named was checked: the six "Built" rows match their pull requests' titles and issues,
  and the items under "Left, in order" and "Waiting on the owner" match their issues' titles.
- Docusaurus is clean: frontmatter intact, in-page anchors match their headings, the four linked pages exist, every
  table has a consistent number of cells, no bare `<` or `{`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **No table from each finding to its issue and state. Fixed on the branch.** #1720 asks for one. The first commit
   had only a table of the five reviews, so eleven findings reached an issue only through the "Left" list, with no
   link to the review that raised them. Fix made: a table of 22 findings, the reviews that raised each, its issue and
   its state.
2. **Rule 2 had no status. Fixed on the branch.** #1720 asks every rule to say whether it is built. Rule 2 now says
   "Not built", with its issue and its place in the order.

### 🔵 Nits / suggestions (Minor)

1. "About a third of the points were already true" was not supported by #1689. It now reads "Several points were
   already true". Fixed.
2. "Two say they could not use the live map" overstated #1689. It now says what each of the two said. Fixed.
3. Review 1's row now uses #1689's wording ("low-data states shouldn't dead-end"). Fixed.
4. The first-tap preview sat under "Waiting on the owner" as if all of #1690 waited. The row now says the rest of
   #1690 doesn't. Fixed.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/1720-usability-design-status`; `Closes #1720`; the issue has the four parts |
| Conventional Commits | Yes | `docs(web_docs): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter; decisions recorded with links |
| Tests | n/a | No behaviour change |
| Other rules | n/a | No code |

**Issue #1720 "Done when":** all six lines are met after the fixes: the reviews section with its findings table, a
status on every rule, "Left, in order" with the reason, one list of the owner's decisions, the "hates" and "loves"
decision with its link, and the docs build (CI).

## Test Coverage

No code, so no tests. The page's numbers and links were checked by hand against GitHub and the repository.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the
head commit.

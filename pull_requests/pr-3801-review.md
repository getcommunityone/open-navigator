---
pr: 3801
branch: docs/3196-news-opinion-plan
title: "docs(news): plan the news opinion layer for the topic maps"
author: claude (cloud worker 9)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: docs(news): plan the news opinion layer for the topic maps

## Summary
Adds one plan page under `web_docs/docs/development/` for #3196's first Done-when line. It reuses the existing news
sources and loader rules, limits tagging to opinion pieces, requires a word-for-word quote, proposes the
`news_story_opinion` contract with PK and FK, and puts the paid read behind the owner's yes with a cap. It doesn't
guess coverage: the figures it gives come from the issue and the repository seeds, and the cost is an estimate whose
token assumptions are written out. Approve with nits.

## Scope of Change
- Files changed: 1 (+~150 / -0)
- Areas touched: web_docs
- Commits: e9a798d docs(news): plan the news opinion layer for the topic maps (#3196)
- Range reviewed: `a40d677..e9a798d`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Docs only. The counts (135 stories, 3 AL; 47 outlets, 13 AL; 50 feeds, 15 AL)
  were checked against the issue and `news_outlet.csv` / `local_news_feeds.csv`. The cost is labelled as an estimate.
- Personal data: clean. Letter writers are kept off served rows.
- Destructive data changes: none.

## Strengths
- Coverage is left unmeasured instead of guessed, with a concrete step that measures it.
- Follows the trend rule (plain sizes only) and the one-layer map rule.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `news-opinion-layer-plan.md`, "Which stories": `/columns/` can also hold news columns that aren't opinion; the
  hand-tagged check in step 3 will show whether to keep it.
- The page isn't linked from `news-podcast-linking-design.md` yet; a one-line pointer would help readers find it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `docs/3196-…`, `Refs #3196` (plan part only) |
| Conventional Commits | Pass | |
| No fabricated data | Pass | see scan |
| Naming / Keys | Pass | proposed mart has PK and FK, no dim/fact |
| Docs | Pass | kebab-case, frontmatter, under `web_docs/docs/development/` |
| GPU and paid compute | Pass | paid run waits for the owner's yes with a cap |

## Test Coverage
Docs only; Documentation Build in CI.

## Verdict
approve-with-nits

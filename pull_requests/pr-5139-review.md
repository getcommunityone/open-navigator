---
pr: 5139
branch: feat/5138-search-first-home-front-door
title: "feat(home): search-first front door matching approved mockup"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-second-reader
head_sha: c62e8b26e0f2dc64e88457bc429701fa73323fd4
verdict: approve-with-nits
---

# PR Review: feat(home): search-first front door matching approved mockup

## Summary

Second-reader review of PR #5139, replacing the automated heuristic review. It found one blocker and four smaller
problems, all fixed in `c62e8b26e0f2` or in the PR description.

## Scope of Change

- `web_app/src/components/home/HomeHero.tsx` and its test
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/components/home/HomeStoryTitle.tsx`, `HomeCandidateTopicCard.tsx`, `HomeDataStories.tsx`, `TopicSelect.test.tsx`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks. Locally, one file at a time: `HomeHero.test.tsx`, `TopicSelect.test.tsx`,
`HomeDataStories.test.tsx` and `HomeV9.sectionOrder.test.ts` pass. No full suite, type check or build was run here.

## Findings

### 🔴 Blocking (Critical)

- **Fixed.** A typed search and the Try chips dropped the page's `?state=&city=` (CLAUDE.md, filters carry over via the
  URL). Both now use `searchPath(query, term)`, which adds `q` to the carried parameters. Tests use
  `query="?state=AL"`.

### 🟡 Should fix (Important)

- **Fixed.** The **Explore data stories** link to `/stories` (issue #5138, Done when) was missing.
- **Fixed.** With no town, the page had two `h1`s (the hero and the story title). The story headings on home are now
  `h2`, so the hero or the town block holds the only `h1`.
- **Fixed.** `site-navigation.md` said a first visit to home opens with the ZIP box and also with the search front door.
- **Fixed.** The PR description said `/` skips `HomeYourTown` when a town is saved. It does not: a saved town shows it.

### 🔵 Nit (Minor)

- The Try chips show live topic names, not the four fixed words listed in issue #5138 (changed on purpose in
  `ca8152cf0`); the issue has no dated line saying so.

## Verdict

**approve-with-nits**

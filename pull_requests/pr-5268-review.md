---
pr: 5268
branch: feat/5264-entertainment-topic-site
title: "feat(web_app): entertainment gets its own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: second reader (a separate session from the author), after the coordinator's first pass
verdict: approve-with-nits
---

# PR Review: feat(web_app): entertainment gets its own topic site, off by default

## Summary
A front page and menu for entertainment, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. No new data is served; the decision list shows no names of speakers.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
Found by the second reader and fixed on this branch:
- The decision list put quote marks around snippets of AI-written summaries, so they read as a speaker's words. The marks
  are removed; the line under the list already says an AI wrote the summaries (tested).
- A shared link to a map page dropped `layer`, so it opened a different map from the one shared. `buildStoryShareUrl`
  keeps it (tested).

### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.

## Verdict
**approve-with-nits**. Run here: `TopicSiteDecisionSearch.test.tsx`, `storyShareUrl.test.ts`; CI runs the rest.

The author's first review marked this PR "held for the owner". The second reader did not lift that hold: whoever merges
checks that the owner has asked for it.

---
pr: 4287
branch: fix/4282-topic-result-links
title: "fix(search): topic results open their decision or meeting, not Page Not Found"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: the authoring agent (no separate reviewer)
head_sha: 0dbc8cb97376de181e8099d8c112fca045c0f58c
verdict: approve
---

# PR Review: fix(search): topic results open their decision or meeting, not Page Not Found

## Summary

Search results for meeting topics linked to a page that doesn't exist. They now open the topic's decision, or its
meeting. Links already saved go to the same place. Nothing blocking was found. The author wrote this review, so it isn't
an independent read.

## Scope of Change

- Areas: api / web_app / web_docs / tests.

## CI Status

See the PR's Checks tab; the four required checks must be green on the latest commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Test rows live in temp tables.
- Personal data and privacy: clean. The new route returns an id and a link.
- Destructive or bulky data changes: none.

## Strengths

- Search and the old-link lookup share one rule, and a database test holds them to the same answer.
- A new test checks every in-site link the API routes build against the web app's routes.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The link test reads the source text, so a link put together in an unusual way could be missed.

## Verdict

**approve**

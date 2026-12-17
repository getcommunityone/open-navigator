---
pr: 4245
branch: fix/4238-docs-header
title: "fix(web_docs): make the docs header line up and match the site's"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
head_sha: f7e70e52d14172fd5353cce5ca169b5c9d8ec768
verdict: approve-with-nits
---

# PR Review: fix(web_docs): make the docs header line up and match the site's

## Summary

Layout and links of the docs header only. The header now spans the page, keeps the name CommunityOne Navigator (#4244), and leads with the four links meant for readers. Developers and Operations stay reachable from the footer. Nothing blocking.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- On a phone the header shows the C1 mark without the name, as before (#1424).

## Test Coverage

`npm run build` passed. Looked at in a browser at 1500 px and 390 px.

## Scope of Change

- 4 files changed, 85 insertions(+), 24 deletions(-)
- Areas touched: web_docs
- Range reviewed: `origin/main...f7e70e52d`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.

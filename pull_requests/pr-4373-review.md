---
pr: 4373
branch: feat/4371-unknown-document-hosts
title: "feat(scrapers): keep agenda links on document sites we don't recognize, and count them (#4371)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: python-packages-specialist subagent (read-only) and coordinator
head_sha: b5c9da713
verdict: approve-with-nits
---

# PR Review: feat(scrapers): keep agenda links on document sites we don't recognize, and count them (#4371)

## Summary

The survey keeps agenda links that go to an outside site with no reader, and a report counts those sites. No outside site is fetched. 35 tests in the new file and the survey tests pass offline.

## CI Status

Required checks are read on the final commit before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. No served path changes what it shows about a person, and no data is deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important), all fixed in this PR

1. News stories, pictures and language-switch links could count as agendas. They are now left out, with tests.
2. Any link to a document store on an agendas page counted, forms included. Forms, applications and policies are now left out.
3. A limited re-read could stall on sites that keep failing. The help text and docs say to use --batch, and the option now needs --types and a real date.

### 🔵 Nit (Minor), left as they are

- A government's second domain that isn't .gov or .us is counted as an outside host. The report's example link makes it easy to spot.
- The progress line doesn't count sites whose earlier result was kept.

## Verdict

**approve-with-nits**

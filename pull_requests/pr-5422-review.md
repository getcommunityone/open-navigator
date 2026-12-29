---
pr: 5422
branch: fix/5421-agents-async-and-utc
title: "fix(agents): UTC timestamps with their zone"
author: BlueHopper6
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 6c4c8d521
verdict: approve
---

# PR Review: the agents stamp times in UTC

## Summary

Seven agent files stamp times in UTC with the zone written down, in place of a call Python is retiring.

## Scope of Change

Seven files in `packages/agents/agents/` and one test file. The changes to `scraper_undetected.py`, and their three tests, were taken out by
the reviewer (see Findings).

## CI Status

GitHub's checks passed on the branch joined with `main`, except `Trusted author`, which can't see a private organization membership and
waits for the owner's label. They run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

One, removed from this branch. `scraper_undetected.py` drives a browser made to pass a site's bot check. Our rules say a bot check means stop
(`AGENTS.md`, "Privacy and data ethics", Scraping). The author's edits to it were sound, but the tool shouldn't be kept or improved. Removing it is a
follow-up issue.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `parser.py` still uses today's date when a document has none. That is older than this change and is in the same follow-up issue.

## Neutrality, privacy and content safety

No text shown to readers changes. No personal data is added.

## Verification

- 5 tests passed before the scraper's part was taken out, and the 2 that remain after. The start time is written out and never compared with an
  older one, so the two kinds can't be mixed.
- The whole change was read line by line.

## Approval

The author is a member of the organization. The owner said on 29 December 2026 that the author is known, and asked for this pull request to be
reviewed, approved and merged.

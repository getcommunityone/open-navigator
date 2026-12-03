---
pr: 1644
issue: 1503
branch: fix/1503-iqm2-robots-timeout-is-error
title: "fix(scrapers): record a robots.txt timeout as error, not robots_disallowed"
reviewed_at: 2026-12-03
reviewer: claude-code (author self-review)
head_sha: 65db00bc064abfa9ee5b54243b09935a054ea0c4
verdict: approve-with-nits
---

# PR Review: robots.txt timeout is an error

## Summary

`PoliteClient._load_robots` treated an unreachable robots.txt as disallow-all, so timeouts were stored as `robots_disallowed`. It now raises `RobotsUnreachable` (status `error`) and nothing is fetched from that host. 5xx still disallows; 4xx still allows. Self-review against `.claude/review-rubric.md`.

## Findings

- No secrets, no personal data, no fabricated figures, no scraping change (fewer fetches, not more). No new table; status stays in the existing set.
- Two regression tests written first and seen failing; full suite 3759 passed, 79 skipped.
- Docs: `web_docs/docs/development/meeting-platform-readers.md` updated.

## Nits

- A failed robots fetch is cached per client, so a host is not retried within one run (intended: avoids repeated 30s timeouts).
- The second "Done when" line (IQM2 meetings landing after a live crawl, crawl delay of 60 seconds) was not checked live. The crawl-delay code was not changed.

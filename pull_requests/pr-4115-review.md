---
pr: 4115
branch: fix/4108-discover-resume
title: "fix(scrapers): a stopped Discover run keeps the channels it found, and a restart repeats nothing"
issue: 4108
reviewed_at: 2026-12-16
head_sha: 778216f4e1f5e65be16fc5032c6987127f20e7ff
verdict: approve-with-nits
---

# Review of PR #4115

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data: none found.
- Destructive data changes: none run by merging. `reopen_lost_channels --apply`, run by hand, clears two check dates on rows that have no channel. Their old values aren't kept; the next Discover run writes new ones.
- Scraping rules: fewer requests than before. The change adds no new host, login or bot-check bypass.

## 🔵 Nits
- A channel whose load fails every time is searched again on every run.
- Places waiting for a search are retried once at the end of their state. If the keys reset later in the run, they wait for the next run.
- `reopen_lost_channels` matches log names, which drop " County", so it can put a city and a county of the same name back in the queue. That only repeats a check.

## Checks
- `pytest` on the Discover, quota and search tests: 147 passed. Whole scrapers suite before the last test fix: 1,207 passed, 1 failed (an expected call list, since fixed).
- Queue counts and the recovery list were read from the local warehouse. No full Discover run has used this code yet.

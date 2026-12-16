---
pr: 4115
branch: fix/4108-discover-resume
title: "fix(scrapers): a stopped Discover run keeps the channels it found, and a restart repeats nothing"
issue: 4108
reviewed_at: 2026-12-16
head_sha: 88823d6411c83df144d8fa313841318a9aa0faff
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
- `pytest` on the Discover, quota and search tests: 147 passed, then 12 in `test_discover_resume_4108.py` after the recovery command's last change. Whole scrapers suite before the last test fix: 1,207 passed, 1 failed (an expected call list, since fixed).
- Queue counts and the recovery list were read from the local warehouse. No full Discover run has used this code yet.

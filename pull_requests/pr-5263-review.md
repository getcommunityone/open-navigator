---
pr: 5263
branch: feat/5260-traffic-safety-topic-site
title: "feat(web_app): traffic safety gets its own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: second reader (a separate session from the author), after the coordinator's first pass
verdict: approve-with-nits
---

# PR Review: feat(web_app): traffic safety gets its own topic site, off by default

## Summary
A front page and menu for traffic safety, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. The new API answer has no names, day, hour or person details (tested); each crash gives less than the crash map already does.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
Found by the second reader and fixed on this branch:
- `/api/traffic-safety/streets` compared city names on letters and digits only, so "Saint Louis" and "St. Louis" were
  different towns and the page could show no crashes for a town that has them (the old doc also gave an example that hid
  this). Both sides now read the whole words Saint, Fort and Mount as St, Ft and Mt (tested with "ST. LOUIS" and
  "SAINT LOUIS"; the same expression checked with a read-only SELECT on the local Postgres). The doc is corrected.

### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.

## Verdict
**approve-with-nits**. Run here: `tests/test_api_deadly_crash_points.py`; CI runs the rest.

The author's first review marked this PR "held for the owner". The second reader did not lift that hold: whoever merges
checks that the owner has asked for it.

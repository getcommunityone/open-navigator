---
pr: 5263
branch: feat/5260-traffic-safety-topic-site
title: "feat(web_app): traffic safety gets its own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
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
None.
### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.

## Verdict
**approve-with-nits**, held for the owner.

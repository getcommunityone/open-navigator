---
pr: 3253
branch: fix/3236-legistar-user-agent
title: "fix(scrapers): one short User-Agent for every meeting portal (#3236)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5); one-constant change, no subagent
verdict: approve
---

# PR Review: fix(scrapers): one short User-Agent for every meeting portal (#3236)

## Summary
In the 11 Dec crawl, every Legistar, IQM2 and Municode Meetings portal failed. These vendors' firewalls refuse the meeting
reader's long User-Agent: Legistar answers 403 to a web address in it, and IQM2 and Municode never answer the long
comment. This happens on the VPN and on the home line, so the home-line retry couldn't help. The PR shortens the
User-Agent to `OpenNavigatorMeetingReader/1.0 (open-navigator)` for every portal. Verdict: approve.

## Scope of Change
- Files changed: 2 (`scrapers/platforms/http.py`, new test), plus this review
- Commits: 12f625b27 (first, Legistar-only), c502bdcaf (replaced by one User-Agent for all portals)
- Range reviewed: `origin/main..c502bdcaf`

## Scans
| Scan | Result |
|---|---|
| Secrets | none |
| Fabricated data in a served path | none |
| Personal data | none |
| Privacy and data ethics (scraping) | passes. The new string still identifies as open-navigator, keeps the robots.txt token `OpenNavigatorMeetingReader`, and is not a browser or search-engine identity. Robots, pacing and 403/429-stop are unchanged. It does not disguise who we are. Dropping the project URL is the only loss; the project name stays. |
| Destructive or bulky data changes | none |

## Repo rules
| Rule | Result |
|---|---|
| Issue first | #3236 has the four parts; branch `fix/3236-...`; `Closes #3236`, `Refs #3237` |
| Conventional Commits | yes, with the co-author trailer |
| New Python in `packages/` | yes |
| Docs with the change | no behaviour or contract change for readers of the docs; the reason is in the code comment and the issues |

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- `scrapers/suiteone/doctext.py` (the document reader) keeps its own `Mozilla/5.0 (compatible; open-navigator/1.0; civic-data)`. It reads documents on city and vendor file hosts, which answered fine today, so it's left alone here.

## Verification
- pytest (scrapers, `-k "platform or legistar or iqm2 or municode or doctext or user_agent"`): 86 passed, 1 skipped.
- Live through `PoliteClient`, robots check included:
  - Legistar Sonoma County events: 4 since 1 Dec, 2 upcoming.
  - IQM2 Acworth calendar: 200.
  - Municode Bristol: 200.
- curl with the new string: Granicus (Chico), CivicClerk (Tuscaloosa) and Swagit (Ellis County) answer as before. Brownsburg (CivicPlus) times out with the old and new strings alike, so that's the site, not the User-Agent.

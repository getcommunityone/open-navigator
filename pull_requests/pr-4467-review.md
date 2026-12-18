---
pr: 4467
branch: cursor/fix-2555-usagov-directory-overrides-c8ad
title: "fix(scrapers): override dead USAGov directory seeds (#2555)"
reviewed_at: 2026-12-18
reviewer: cursor-cloud-agent
verdict: approve-with-nits
---

# PR #4467 review

## Scans

| Scan | Result |
|---|---|
| Secrets | Clean — no credentials or `.env` content in the diff |
| Fabricated data | Clean — no served API/UI numbers; seed URLs are real directory links checked with curl |
| Personal data | Clean |
| Privacy / nonprofit | Clean — public government/association directories only; scraping identity stays `open-navigator` |
| Destructive data | Clean — no cache or warehouse deletes |

## Compliance

| Rule | Notes |
|---|---|
| Issue first | Refs #2555 (four parts present). Branch `cursor/fix-2555-…-c8ad` matches cloud PR conventions (#4451). |
| Conventional Commits | Yes |
| New Python in packages/ | Yes — crawler change under `packages/scrapers`; no new `scripts/` |
| Docs | Updated governed page under `web_docs/docs/data-sources/` |
| Tests | New unit tests for overrides CSV, MN slow host, and timeout retry |

## Findings

### Nits

- **🔵 Nit:** Colorado's LGIS landing page is a JS app (`dlg_lgis_ui_pu/`). The override is the correct official entry point (USAGov's old JSF URL 404s), but a polite HTML crawl may only get the terms shell until a deeper reader exists. Same class of limit as Texas TML. Not blocking for this PR: the seed and crawl wiring are what #2555 asked for; a fuller CO reader would be its own issue if needed after a re-crawl.
- **🔵 Nit:** Ohio's override is the DPS county EMA director list (government `.gov`, returns 200 with county website links). It is not a full city/village directory; the issue's Done when is a working seed URL so the crawl can start. Cities remain on league/`alt_sources` where available.

## Verification run here

- `pytest packages/scrapers/tests/test_usagov_directory_overrides_2555.py packages/scrapers/tests/test_state_directory_crawl_home_line.py` — 9 passed
- Curl as `open-navigator`: old USAGov paths for CO/ID/MD/OH/PA/WV/WY → 404; override URLs → 200

## Not blocking (left on #2555)

- Operator re-crawl of the overridden states (measure first; not started in this cloud session)

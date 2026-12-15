---
pr: 3735
branch: feat/772-youtube-channel-from-embeds
title: "feat(scrapers): find a jurisdiction's YouTube channel from videos embedded on its own site"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: feat(scrapers): find a jurisdiction's YouTube channel from videos embedded on its own site

## Summary
Implements #772's contract: video-id extraction from embed, watch and short links; oEmbed resolution of up to
`YOUTUBE_EMBED_RESOLVE_MAX` ids behind the VPN guard; `website_embed` candidates that still pass the
other-government title guard. Each Done-when check has a test with the network faked. Verdict: approve.

## Scope of Change
- Files changed: 3 (module, new test file, doc)
- Areas touched: packages, web_docs
- Commits: baf17f1 feat(scrapers): find a jurisdiction's YouTube channel from videos embedded on its own site
- Range reviewed: `origin/main..baf17f1`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | see the PR's checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets, fabricated data, personal data, destructive changes: clean.
- Scraping ethics: oEmbed is YouTube's public endpoint, called at most 3 times per site, one at a time, behind the VPN
  guard, with the shared `open-navigator` client; a non-200 is not retried.

## Strengths
- Embeds are read only from pages the scrape already fetched; no extra page requests.
- `website_embed` stays out of `website_scrape`'s trusted/promotable prefixes, so an embedded third-party video can't
  become a primary channel on its own.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Ids are collected only from the homepage and follow-up pages, not from site-search result pages.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/772-...`, `Closes #772` |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | |
| Docs | Yes | `youtube-channel-rules.md` |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | 6 new; neighbouring suites pass (89 passed, 2 skipped) |

## Test Coverage
Extraction, oEmbed resolution and the VPN guard, the other-government guard, the cap and the off switch.

## Verdict
approve.

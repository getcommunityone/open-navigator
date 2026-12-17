---
pr: 4246
branch: fix/4244-communityone-navigator
title: "fix(brand): say CommunityOne Navigator in the header, emails and AI assistant"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(brand): say CommunityOne Navigator in the header, emails and AI assistant

## Summary
Puts "CommunityOne" over "Navigator" back in the site header and uses the same name in emails, settings, the MCP server
and the public docs pages. It is a text change: no data, route, key or identifier changes. The header test now fails if
the old name returns. The coordinator that wrote the change also reviewed it; no separate reviewer ran. The verdict is
approve-with-nits.

## Scope of Change
- Files changed: about 119, almost all one-line name changes in web_docs
- Areas touched: web_app / api / packages (core-lib, mcp-server) / tests / web_docs
- Range reviewed: `024ac9d55..d48ecbea9` plus the commit that adds this file

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- All four clean: only names in text changed.

## Strengths
- The decision is written down with its history, and a test enforces it, so it can't be flipped quietly again.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
1. Fixed. The bulk rename changed the documented default of `ACCESSIBILITY_USER_AGENT`, which the code doesn't send. The
   docs line is back to the real value.
2. Fixed. The pitch deck is built from `web_docs/deck/slides/`; only the built copy had been renamed, which failed the
   Documentation Build. The slides are renamed and the deck rebuilt.
### 🔵 Nits / suggestions (Minor)
- Text messages say "CommunityOne Navigator" too. No Twilio account exists yet (owner, 2026-12-16), so no registered name
  has to match.
- The sign-in setup page now names the app "CommunityOne Navigator"; the apps registered with Google and Facebook may
  still show the old name until the owner changes them there.
- Working notes under `web_docs/docs/development/` keep the old name as a record.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4244, four parts, under MAP-16.4 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | `seo-brand-disambiguation.md` records the decision |
| Tests | Yes | `SiteHeader.test.tsx` requires the new name and rejects the old one |

## Test Coverage
Vitest 3,321 passed; the 4 header tests that timed out on a busy machine passed when re-run (5 of 5). pytest: 395 passed and
1 skipped for core-lib, SEO, unsubscribe and incoming texts; mcp-server 122 passed. Header checked in Chromium at 1280,
700 and 390 px. `tests/db` runs in CI. The docs build passes locally.

## Verdict
approve-with-nits. Nothing must change first.

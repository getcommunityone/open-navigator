---
sidebar_position: 60
title: SEO brand disambiguation
description: The product is named "CommunityOne Navigator" everywhere a reader sees it, and the organization stays "CommunityOne".
---

# SEO brand disambiguation

**Issue:** [#2192](https://github.com/getcommunityone/open-navigator/issues/2192) · **Decided:** 6 Dec 2026

## Current decision (owner, 16 Dec 2026, #4244): CommunityOne Navigator

- The product is **CommunityOne Navigator** everywhere a reader sees a name: the header, page titles, emails, text
  messages, the AI assistant server and the docs. Register that name with the phone carriers when the Twilio account is
  set up (planned for January 2027), so the texts match it. In the header, "CommunityOne" is on the first line and "Navigator" on the second.
- Don't write "Open Navigator" or "by CommunityOne". The owner: "This Open Navigator is confusing our branding and
  search." The change was first made on 7 Dec 2026 (#2350, #2351), then undone in the header on 11 Dec (#3280).
  `SiteHeader.test.tsx` now fails if the old name comes back.
- The old name stays in two places: the hidden `alternateName` search data, which tells search engines both names are
  one site, and code names (the repository, packages, the crawler's user agent).

Everything below is the 6 Dec record. Where it says "CommunityOne Open Navigator", the term is now "CommunityOne
Navigator".

## The problem

A Google search for "CommunityOne" puts communityone.io, a Discord community bot unrelated to us, first. It has the
Sitelinks and the Knowledge Panel. communityone.com comes second, with no Sitelinks. Google gives Sitelinks almost only to
the first result for a site's own name. Our sitemap, page titles and structured data are already in place (#1430, #1559),
so the remaining gap is the name itself: the other site has more history and links for those exact words.

## What we chose

- **The organization keeps the name CommunityOne.** It's the 501(c)(3)'s name, on the IRS record and every social profile.
  Renaming would throw away the signals we have. `tests/test_seo.py` still requires the Organization and WebSite name to
  be exactly `CommunityOne`.
- **The search term we own is "CommunityOne Open Navigator".** It's the brand plus the app name, and no other site uses
  it. It's the home page's `<title>` (`CommunityOne Open Navigator | Local government decisions`, 56 characters, under
  Google's cutoff) and its server-rendered `<h1>`, and an `alternateName` in the Organization and WebSite JSON-LD.
- **A `disambiguatingDescription`** on both nodes says what we are (a U.S. nonprofit civic data site, in Tuscaloosa,
  Alabama). It doesn't name the other site.
- **Other pages keep the `| CommunityOne` suffix.** Short suffixes leave room for the page's own name, and the home page
  carries the longer term.

## What we didn't choose

- **Lead with "Open Navigator" alone.** It's a generic two-word phrase, hard to own by itself, and it drops the
  organization's name that every outside record (IRS, social profiles) uses.
- **Try to outrank the other site for "CommunityOne" with on-page changes.** On-page changes can't beat its history.
  Outside evidence can: a Wikidata item, a Candid profile, directory listings and links that use the name. Those need the
  owner's accounts and are listed in [SEO and Google Sitelinks](../operations/seo-sitelinks.md#off-site-checklist-owners-accounts).

## How we'll know

In Search Console, under **Performance → Search results**, filter by the query `CommunityOne Open Navigator`, then by
`CommunityOne`. The first should rank first once Google has recrawled the home page. The second moves only as the
off-site signals build up.

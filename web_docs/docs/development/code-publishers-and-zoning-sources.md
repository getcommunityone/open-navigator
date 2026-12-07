---
title: Code publishers and zoning sources
description: Where a city's or county's laws in force and its zoning map can be read, what each publisher's robots.txt and front door allowed on 7 December 2026, and which sources we can use under the public-laws rule (#2328).
sidebar_label: Code publishers and zoning sources
---

# Code publishers and zoning sources

To map short-term rental policy by city and county, and to say what a neighbourhood allows, we need two things the
meeting record doesn't hold. The first is **the law in force**: a place's codified code and its ordinances. The second
is **its zoning map**: which district an address is in. Open States doesn't hold either, because it covers state
legislatures only. It does help with state laws that limit what cities may do about short-term rentals.

The rule for reading laws is the public-laws exception in `AGENTS.md` and
[Privacy and data ethics](./privacy-and-data-ethics.md) (#2328): read politely, identify as `open-navigator`, never
pass a bot check, and never train a model on the text.

## What each source allowed on 7 December 2026

Checked from a cloud session, identified as `open-navigator (civic research)`.

| Source | Who runs it | robots.txt for `User-agent: *` | Front door for our client | Can we use it now? |
|---|---|---|---|---|
| Municode Library (`library.municode.com`) | CivicPlus | `Allow: /`; `Content-Signal: search=yes, ai-train=no, use=reference`; `Disallow: /` only for named AI crawlers | 403 with a Cloudflare bot check ("Just a moment…") on every page tried, including a code page | **No, not automatically.** Ask for access. Meanwhile, link to the section. |
| American Legal Publishing (`codelibrary.amlegal.com`) | now redirects to ICC (`amlegal.com` → `icccodesolutions.org`) | same as Municode | 403, Cloudflare bot check | **No, not automatically.** Ask ICC for access. |
| eCode360 (`ecode360.com`) | General Code, now redirects to ICC | same as Municode | 403, Cloudflare bot check | **No, not automatically.** Ask ICC for access. |
| Code Publishing Company (`www.codepublishing.com`) | Code Publishing | allows pages; disallows search, scripts, `*.pdf`, `/*_*.html` and mobile views | front page answered | **Yes, politely**, for the code pages robots.txt allows. Not the PDFs. |
| Open Law Library (e.g. `code.dccouncil.gov`) | Open Law Library, for the government | `Allow: /`; `Content-signal: search=yes, ai-train=no` | 200, the code itself | **Yes, politely.** |
| National Zoning Atlas (`www.zoningatlas.org`) | Cornell and partners | allows pages, apart from `/api/` and site tools; blocks named AI crawlers | 403, Cloudflare bot check | **No, not automatically.** Use their downloads if they publish them, or ask. |
| The government's own site (code PDFs, ordinance pages, GIS open data) | the city or county | varies | varies | **Yes, politely.** This is the safest source. |

We couldn't read the publishers' terms pages: `www.municode.com` answered with the same bot check, and `amlegal.com`
and `generalcode.com` redirect to ICC, whose host this session doesn't reach. The robots.txt content signals above are
the publishers' own published statement.

## Why the bot check matters

robots.txt lets a generic crawler in, but the bot check stops any client that doesn't run the challenge in a browser.
Passing it with a headless browser would be getting past a block, which our rules forbid, so we don't. The legitimate
ways in:

1. **Ask the publisher.** CivicPlus for Municode, ICC for American Legal and General Code. They may offer a feed or
   a partner arrangement.
2. **The government's own copy.** Many cities post their short-term rental ordinance as a PDF or a page, and the
   ordinance usually appears in the meeting packet that adopted it. Our `ordinances` table already holds Legistar
   legislation text.
3. **Cloudflare's verified-bot programme.** A well-behaved crawler can apply to be recognised, so that it is let
   through openly rather than by disguise.

## Zoning maps

There is no national zoning file. Each city or county publishes its own zoning layer, usually as a "Zoning" layer on
an ArcGIS Hub open-data site, sometimes gathered by a state GIS clearinghouse. These are government open data and can
be read politely. A zoning map only tells you an address's district, such as R-1. What that district allows for
short-term rentals is in the code text, so a neighbourhood answer needs both.

## Next steps

- Pick the pilot places, then find each one's code: the government's own copy first, then Code Publishing or Open Law
  Library.
- For places on Municode, American Legal or eCode360, the owner contacts the publisher. Until then the page links to
  the section and says that the rule hasn't been read yet.

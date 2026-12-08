---
title: Brand name
sidebar_label: Brand name
description: The product is CommunityOne Navigator; the organization is CommunityOne. Where each name is used, and where the old name stays.
---

# Brand name (#2350, #2351)

**Decision (owner, 2026-12-07):** the product is **CommunityOne Navigator**, and the organization is **CommunityOne**.
"Open Navigator by CommunityOne" read as two names for one thing and confused people with the company name, so it is
no longer used anywhere a reader sees it.

## Where each name goes

| Place | Name |
|---|---|
| Logo and header | "CommunityOne" over "Navigator" (`SiteHeader`, the docs navbar) |
| Page titles, `og:title`, `twitter:title`, `og:site_name` | CommunityOne Navigator |
| Share text ("… · CommunityOne Navigator") | `SHARE_SITE` in `web_app/src/utils/storyShareCopy.ts` |
| Chart sources ("CommunityOne Navigator, local meeting recordings …") | `web_app/src/utils/stanceGame.ts` |
| Installed app (PWA manifest) | CommunityOne Navigator |
| JSON-LD `Organization` and `WebSite` `name` | CommunityOne |
| JSON-LD `alternateName` | "CommunityOne Navigator", "Open Navigator" |

## Where the old name stays

- **JSON-LD `alternateName`** keeps "Open Navigator", so search engines link pages that used the old name to the new one.
- **Code and the repository** keep `open-navigator` (package names, paths, the GitHub repository, log lines). Renaming
  them would break links, imports and deploys for no reader benefit.
- **Older pages under `web_docs/docs/`** still say "Open Navigator" in places. Fix them when you next edit them; there's
  no need to sweep every page at once.

The SEO tests (`tests/test_seo.py`) check the titles, the home heading and the `alternateName` list against
`web_app/src/data/seo/routes.json`.

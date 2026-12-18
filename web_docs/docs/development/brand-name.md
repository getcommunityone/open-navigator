---
title: Brand name
sidebar_label: Brand name
description: The product is CommunityOne Navigator; the organization is CommunityOne. Where each name is used, and where the old name stays.
---

# Brand name (#2350, #2351)

**Decision (owner, 2026-12-07):** the product is **CommunityOne Navigator**, and the organization is **CommunityOne**.
"Open Navigator by CommunityOne" read as two names for one thing and confused people with the company name, so it is
no longer used anywhere a reader sees it.

**Extended (owner, 2026-12-17, #4300):** the old name is gone from the docs, data contracts, code text and root files
too, because people and agents copied it from there. The nonprofit's name is also CommunityOne Navigator; "CommunityOne"
is the short form. The logo keeps its two lines, "CommunityOne" over "Navigator".

## Where each name goes

| Place | Name |
|---|---|
| Logo and header | "CommunityOne" over "Navigator" (`SiteHeader`, the docs navbar) |
| Page titles, `og:title`, `twitter:title`, `og:site_name` | CommunityOne Navigator |
| Share text ("… · CommunityOne Navigator") | `SHARE_SITE` in `web_app/src/utils/storyShareCopy.ts` |
| Chart sources ("CommunityOne Navigator, local meeting recordings …") | `web_app/src/utils/stanceGame.ts` |
| Installed app (PWA manifest) | CommunityOne Navigator |
| JSON-LD `Organization` and `WebSite` `name` | CommunityOne |
| Copyright line (`LICENSE`), `CITATION.cff` and the credit we ask for | CommunityOne Navigator, linked to `https://www.communityone.com` (#4301) |
| JSON-LD `alternateName` | "CommunityOne Navigator", "Open Navigator" |

## Where the old name stays

- **JSON-LD `alternateName`** keeps "Open Navigator", so search engines link pages that used the old name to the new one.
- **Code and the repository** keep `open-navigator` (package names, paths, the GitHub repository, log lines). Renaming
  them would break links, imports and deploys for no reader benefit. The crawler's user agent (`OpenNavigator…`,
  `open-navigator`) stays too, because sites know us by it.
- **Names set outside this repository** stay until they change there: the Facebook login app (`legal/data-deletion.md`),
  a Google Drive folder (`data-requests.md`) and Databricks projects that already exist.
- **Prompt text sent to a model** (`prompts/openpublica_summary_rewrite.md`) changes only with a new prompt version.
- **Records of the past** keep the words used then: `pull_requests/`, `development/archive/` and quoted decisions.

`tests/test_brand_name.py` fails when "Open Navigator" appears in any other tracked file. Its exceptions list gives the
reason for each file.

The SEO tests (`tests/test_seo.py`) check the titles, the home heading and the `alternateName` list against
`web_app/src/data/seo/routes.json`.

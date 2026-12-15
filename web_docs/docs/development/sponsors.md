---
title: Sponsors and supporters
description: How sponsors, grants and in-kind discounts are listed on the About page, what each tier means, and how to add one.
---

# Sponsors and supporters

Issue: [#3580](https://github.com/getcommunityone/open-navigator/issues/3580). The About page (`/about#sponsors`)
thanks the Gold sponsor. The root README and the list below name that sponsor and the software grants.

## Tiers

| Tier | Meaning |
| --- | --- |
| Gold | The tier the owner assigns to the largest ongoing support. VidNavigator is Gold (owner, 2026-12-14). |
| Silver | Set by the owner. |
| Bronze | Set by the owner. |
| In-kind | A discount or free plan that isn't a named sponsorship. |

The owner sets each sponsor's tier. A tier with no sponsors is not shown.

## Listed sponsors

The root README (`## Sponsors`) and this page name the same organizations ([#3612](https://github.com/getcommunityone/open-navigator/issues/3612)). Dollar amounts are not shown. The About page lists the Gold sponsor from `SPONSORS`. The in-kind software grants are linked from the README.

| Organization | Tier | Gives | URL |
| --- | --- | --- | --- |
| VidNavigator | Gold | Video transcription and extraction credits (enterprise account) | [vidnavigator.com](https://vidnavigator.com) · [GitHub](https://github.com/vidnavigator/vidnavigator-python) |
| Anthropic | In-kind | Claude for Nonprofits: Claude AI access (#3620) | [claude.com/solutions/nonprofits](https://claude.com/solutions/nonprofits) |
| Google | In-kind | Google Workspace for Nonprofits: email, Drive and Docs (#2860) | [google.com/nonprofits](https://www.google.com/nonprofits/) |
| Adobe | In-kind | Adobe Express for Nonprofits: graphics and outreach material (#2861) | [Adobe Express for Nonprofits](https://www.adobe.com/express/business/nonprofits) |
| Atlassian | In-kind | Jira, on a community license (#2862) | [Atlassian community license](https://www.atlassian.com/software/views/community-license-request) |
| Microsoft | In-kind | Azure for Nonprofits: cloud credit (#2863) | [Azure for Nonprofits](https://www.microsoft.com/en-us/nonprofits/azure) |
| Microsoft | In-kind | Microsoft 365 for Nonprofits: Office apps and SharePoint (#3779) | [Microsoft 365 for Nonprofits](https://www.microsoft.com/en-us/nonprofits/microsoft-365) |
| Intuit (through TechSoup) | In-kind | QuickBooks bookkeeping discount (#2864) | [TechSoup: Intuit QuickBooks](https://www.techsoup.org/intuit) |
| GitHub | In-kind | GitHub for Nonprofits: code hosting, and free automated checks because our code is public (#3777) | [GitHub for Nonprofits](https://github.com/solutions/industry/nonprofits) |

The owner reported the original in-kind grants as approved on 2026-12-09 (`request: granted`), and Anthropic's Claude for Nonprofits as approved on 2026-12-14. Microsoft 365 was confirmed on 2026-12-15 from Microsoft's own records of our nonprofit pricing. On 2026-12-15 the owner confirmed that CommunityOne is in GitHub's nonprofit program. The automated checks are free because this repository is public. The program also offers a free Team plan; don't list it until our organization is on it. Esri's Nonprofit Program (#2859) is still drafted, so it is not listed.

## Add a sponsor

1. Confirm with the owner: the name, the tier and one plain line on what they give. Never list a sponsor, tier or
   amount that the owner hasn't confirmed (`CLAUDE.md`, "No Fabricated Data").
2. Add an entry to `SPONSORS` in `web_app/src/data/sponsors.ts`: `name`, `url`, `tier`, `gives`.
3. The test in `web_app/src/components/SponsorsSection.test.tsx` covers the rendering; add a line there if you add a
   tier.

Dollar amounts are not shown on the site.

---
title: Sponsors and supporters
description: How sponsors, grants and in-kind discounts are listed on the About page, what each tier means, and how to add one.
---

# Sponsors and supporters

Issue: [#3580](https://github.com/getcommunityone/open-navigator/issues/3580). The About page (`/about#sponsors`)
thanks the organizations that give CommunityOne their services free or at a discount.

## Tiers

| Tier | Meaning |
| --- | --- |
| Gold | The tier the owner assigns to the largest ongoing support. VidNavigator is Gold (owner, 2026-12-14). |
| Silver | Set by the owner. |
| Bronze | Set by the owner. |
| In-kind | A discount or free plan that isn't a named sponsorship. |

The owner sets each sponsor's tier. A tier with no sponsors is not shown.

## Add a sponsor

1. Confirm with the owner: the name, the tier and one plain line on what they give. Never list a sponsor, tier or
   amount that the owner hasn't confirmed (`CLAUDE.md`, "No Fabricated Data").
2. Add an entry to `SPONSORS` in `web_app/src/data/sponsors.ts`: `name`, `url`, `tier`, `gives`.
3. The test in `web_app/src/components/SponsorsSection.test.tsx` covers the rendering; add a line there if you add a
   tier.

Dollar amounts are not shown on the site.

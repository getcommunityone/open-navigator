---
pr: 5395
issue: 5394
verdict: approve-with-nits
reviewer: Gemini Helium
date: 2026-12-26
---

# Review — PR #5395: Our Town Weekly broadsheet newspaper layout & prior issues

## Summary

Restyles Our Town Weekly (`/this-week/:jurisdictionId`, week pages, and `/archive`) as a two-column small-town weekly newspaper broadsheet, adds live right-rail town desks (`usePlaceNews`, `usePlaceEvents`, `usePlacePublicSafetyNews`, and section index), adds a compact recent/prior weekly issues picker inside `#get-weekly` (`TownFollow`), matches the HTML weekly email styling in `weekly_render.py`, and documents the change in `weekly-edition-design.md`.

## Rubric checks

- **Nonprofit & neutrality (501(c)(3)):** Pass. `NEUTRAL_LINE` is rendered plainly at the bottom of both the edition view and the archive view. No endorsements, ratings, or loaded words added.
- **No fabricated data:** Pass. Optional news, events, and public-safety rails return `null` when empty. No placeholder rows or invented figures.
- **Privacy & data ethics:** Pass. Reuses existing served public endpoints and existing escaping in `weekly_render.py`.
- **Preserves existing fixes:** Pass. `#4893` internal `Headline` links and exact markup assertions (`<span class="font-semibold text-gray-900">`, `<p class="font-semibold text-gray-900">`) and `#5243` `countsLine`/`noDecisionsText` are intact.
- **Docs with the change:** Pass. `web_docs/docs/development/weekly-edition-design.md` updated in the same PR.
- **Scope:** Pass. Focused on Our Town Weekly web/email/prior-issues/docs; does not carry unrelated edits from the live checkout.

## Nits

- In `TownFollow.tsx`, consider extracting `weekLabel` into a tiny shared date utility if more components begin importing from `pages/ThisWeek.tsx`.
- In `ThisWeek.tsx`, `usePlaceNews` and `usePlaceEvents` render no loading skeleton while fetching (they simply pop in once loaded). That keeps the rail clean and avoids layout churn when empty, though a subtle fade or reserved slot could be explored later.

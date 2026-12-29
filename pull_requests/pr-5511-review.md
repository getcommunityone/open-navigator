---
pr: 5511
branch: fix/5510-maps-section-one-name
title: "fix(web_app): the page the Maps tab opens is named Maps, and the cards page gets its own name (#5510)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2); the automated scan ran first. No second reader: the change is two names, in four files.
verdict: approve-with-nits
---

# PR Review: fix(web_app): the page the Maps tab opens is named Maps, and the cards page gets its own name (#5510)

## Summary
Since #5505 the **Maps** tab opens the map explorer. That page was still headed and titled "Explore community data",
and its "Data stories" link opened a page headed "Maps". `web_app/src/utils/plainNames.ts` has the rule this broke:
"One list, so a page, its link and its title can't disagree." The owner asked on 26 December 2026 for "the map data
explorer kept and called Maps" (#5429).

This PR gives each page the name its link has:

- The map explorer is **Maps** (`PLAIN_NAMES.explore`): heading, browser title, account menu item, footer link and
  the Page not found card.
- The page at `/maps` is **Data stories and more maps** in its browser title and for screen readers. On screen it
  leads with its first section's own heading, "Data Stories", the words on the link that opens it.

No address, API or data changes.

## Scope of Change
- `web_app/src/utils/plainNames.ts`: `explore: 'Maps'`.
- `web_app/src/data/seo/routes.json`: the explorer's title is "Maps"; `/maps` is "Data stories and more maps".
- `web_app/index.html`: the hand-typed link list for search engines names the explorer "Maps".
- `web_app/src/pages/MapsPage.tsx`: the `h1` text, kept for screen readers only.
- Tests: `plainNames.test.ts` (new test), `MapsPage.test.tsx` (new test, two changed lines), `routeMeta.test.ts`.
- Docs: `web_docs/docs/development/top-navigation-decision.md`, `site-map.md`, `guides/site-navigation.md`,
  `operations/seo-sitelinks.md`.

## CI Status
See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. No number is added or changed.
- Personal data: none.
- Neutrality: two page names. No wording about legislation, candidates or religion.
- Content safety: no new feed, text or media from a third party.
- Destructive data changes: none. `/maps`, `/stories` and `/data-explorer/…` open what they opened before.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
One, found by looking at the page, and fixed before the first push.

1. **Two headings said nearly the same thing.** With the `h1` shown, `/maps` opened on "Data stories and more maps"
   directly over the first section's own large heading, "Data Stories". **Fixed:** the `h1` is kept for screen readers
   and the browser title (`class="sr-only"`), and the page leads with "Data Stories". A dated note on issue #5510
   records the change to the contract. Picture: `after-1440-cards.png`.

### Checked, and fine
- **Every place a reader sees the explorer's name comes from one constant.** The heading
  (`DataExplorerLayout.tsx`), the account menu item (`SiteHeader.tsx`), the footer link (`footerLinks.ts`), the Page
  not found card (`NotFound.tsx`) and the page-close name (`pageClose.ts`) all read `PLAIN_NAMES.explore`. The two
  typed copies, `routes.json` and `index.html`, are now tied to it by a test.
- **No two pages share a title.** A test checks that "Maps" is the title of the explorer's route only.
- **The server reads the same names.** `api/seo.py` takes titles from `routes.json`. Its tests, run here with no
  database setting: `pytest tests/test_seo.py tests/test_brand_name.py tests/test_research_catalogue_4762.py`,
  88 passed.
- **Web tests.** `npx vitest run --changed origin/main --maxWorkers=2`: 124 test files, 1,222 passed, 0 failed.
  After the heading change, the three files it touches again: 28 passed, 0 failed. Scoped `tsc`: exit 0. `eslint`
  on the changed files: exit 0.
- **Real clicks in a local browser, 1440 px.** The footer's Maps link opens the explorer: headed "Maps", titled
  "Maps | CommunityOne", Maps tab current. The account menu's Explore section lists "Maps", marked current. Data
  stories opens `/maps`: titled "Data stories and more maps | CommunityOne", leading with "Data Stories", Maps tab
  still current. The Page not found card reads "Maps".
- **Phone.** At 320 and 390 px neither page scrolls sideways, and "Explore community data" appears on neither. The
  explorer's heading was already for screen readers only below 640 px.
- **Docs.** The old name stays only where a page says what a thing used to be called.

### 🟡 Nits
- The account menu now shows "Maps" twice: in its top row of sections and under Explore. Both opened the same page
  before this PR, under two names. The Explore section dates from when the explorer was not in the main menu (#672).
- In that menu's top row, "Your Town" and "How it works" break across two lines at 1440 px. On main already.
- `/maps` and `/stories` ("All data stories") both list the stories. Folding one into the other is a larger change,
  and two other pull requests are open on those pages (#5378, #5427).
- The explorer's description for screen readers still says only "American Community Survey (ACS) 5-year estimates",
  though the page also maps meeting topics.

## Not checked
A real phone, Safari, Firefox, a screen reader. GitHub runs the whole suites.

## Pictures
- The explorer: `pull_requests/assets/5511/before-1440-explorer.png`, `after-1440-explorer.png` (account menu open)
- The page at `/maps`: `pull_requests/assets/5511/before-1440-cards.png`, `after-1440-cards.png`

## Verdict
**approve-with-nits.** Nothing blocking.

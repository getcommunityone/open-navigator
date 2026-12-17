---
sidebar_position: 10
title: SEO and Google Sitelinks
description: How communityone.com tells search engines about its pages, and the Search Console steps only the owner can do.
---

# SEO and Google Sitelinks

Google chooses Sitelinks (the extra links under a site's main search result) by itself. Nothing in the page asks for
them. What a site can do is make its structure easy to read: a sitemap that lists the real pages, a distinct title and
description on each page, plain links between pages, and consistent brand signals. Issue
[#1430](https://github.com/getcommunityone/open-navigator/issues/1430) set those up.

## What the site serves

| Piece | Where it comes from |
|---|---|
| `/sitemap.xml` | Sitemap index, built by FastAPI (`api/routes/seo.py`). It points to `/sitemap-app.xml`, the detail sitemaps below and the docs' `/docs/sitemap.xml`. |
| `/sitemap-<kind>-<n>.xml` | The detail pages, 50,000 URLs a file (`api/seo_detail.py`, [#2206](https://github.com/getcommunityone/open-navigator/issues/2206)). `kind` is `meetings` (`public.event_meeting`, `lastmod` = meeting date), `bodies` (committees and councils with at least one meeting, `public.governing_body`, `lastmod` = last meeting), `decisions` (`public.event_decision`, `lastmod` = extraction date) or `bills` (`public.event_bill`, `lastmod` = extraction date). `n` starts at 1. The index lists as many files as each table needs, from a count cached for an hour. If a table can't be counted, it's left out rather than guessed. Meetings whose recording title marks a student event are not listed, nor are the decisions and bills taken from them (AGENTS.md, "Minors and students"). Each file runs from one id to the next file's first id, so no file needs a deep `OFFSET`. Person pages are never listed. |
| `/sitemap-app.xml` | Built per request (cached for an hour) from the public routes in `web_app/src/data/seo/routes.json`, every live data story (curated topics with linked meetings), and each story's state page (`/stories/<slug>/<state-slug>`, e.g. `/stories/guns/new-york`, #2216) for states with at least 25 linked meetings (`SITEMAP_STATE_MIN_MEETINGS`). A story's `lastmod` is the date of its newest linked meeting; a static page's `lastmod` is the deploy date. Private pages (`/dashboard`, `/profile`, `/settings`, `/admin` and others) and `/api/` are never listed. |
| Page `<title>`, description, canonical, OpenGraph and Twitter tags | Rendered into the first HTML response by `api/seo.py`, so crawlers and link previews see them without running JavaScript. On the Hugging Face Space, nginx sends page requests to `GET /api/spa-shell` (`.huggingface/nginx.conf`) and falls back to the plain shell if the API is down. In the app, `RouteMetaSync` keeps them current as the reader moves between pages. |
| Titles | The home page reads `"CommunityOne Navigator \| Local government decisions"` (`site.defaultTitle`), and its server-rendered `<h1>` reads `CommunityOne Navigator` (`site.homeHeading`). Why that wording: [SEO brand disambiguation](../development/seo-brand-disambiguation.md) (#2192). Other pages read `"<page> \| CommunityOne"`. Story pages read `"Gun control — Data story \| CommunityOne"`, or `"Gun control in Alabama — Data story \| CommunityOne"` at `/stories/guns/alabama` (or `?state=AL`). Story titles and ledes come from `web_app/src/data/seo/story-copy.json`, the same copy the stories use. |
| Structured data | `web_app/index.html`: Organization (name **CommunityOne**, `alternateName` CommunityOne Navigator and Open Navigator, the old name, a `disambiguatingDescription`, logo `communityone_logo_512.png`, `sameAs` to the official profiles), WebSite with SearchAction, WebApplication (CommunityOne Navigator, created by CommunityOne), and an ItemList of the main public sections. Story pages also get a BreadcrumbList (Home › Data stories › topic › state). Meeting pages (`/meetings/<id>`) also get an `Event` (#2217) from `api/seo_detail.meeting_event_jsonld`: `name` (the body), `startDate`, `location` (place and state, country US), `organizer` (the body, linking its page) and `url`, each only when the warehouse row has it. With no meeting date, or for a student event, there is no Event block. `eventAttendanceMode` is left out because no warehouse column says whether a meeting was in person, online or both. Every JSON-LD block escapes `</`. `tests/test_seo.py` checks every block. |
| Detail page meta | A meeting (`/meetings/<id>`), committee (`/bodies/<id>`), decision (`/decisions/<id>`) or bill (`/bills/<id>`) page reads its own record (`api/seo_detail.py`, #2206). Titles: `{body} meeting — {place}, {ST} · {Mon D, YYYY}`, `{body} — {place}, {State}`, `{headline} — {place}, {ST}` and `{number}: {title} — {place}, {ST}`, each with ` \| CommunityOne`. The description is the record's summary or statement, cut at 160 characters. The page text adds the full summary, the meeting's decisions and links to the committee and meeting pages. A missing value is left out, never filled in. A record that doesn't exist, a student-event meeting, and a decision or bill taken from one get `noindex`. The lookup is cached for an hour (ten minutes for a missing record) and gives up after 1.5 seconds. The page then keeps the site's default meta. After three failed lookups in a row, lookups pause for 30 seconds. |
| Person pages | A person page (`/person/<id>`) is in no sitemap and gets `noindex, follow`, unless the person is a public official on the record: a row in `public.person_government`, the table the person page reads. Then the page gets `index, follow` (`person_meta` in `api/seo_detail.py`, #2224). A role that can't be read (the warehouse is slow or down) counts as unknown, so the page stays `noindex`. The app's own `routeMeta()` treats every person page as `noindex` on in-app navigation; only the server marks an official's page indexable. |
| Story heading | The story page's `<h1>` is the plain sentence ("America is divided on short-term rentals."), visually hidden. The place and topic controls sit beside it in a `div` (`components/stance/SentenceHeading.tsx`), because a `<select>` inside a heading makes every option part of the heading's text (#2206). |
| Page text before JavaScript | `render_body()` in `api/seo.py` fills the shell's `<div id="root">` with a `<main data-seo-fallback>` block: an `<h1>` with the page's name, a `<p>` with its description (a story's lede on story pages), and a `<nav>` of plain links to every `routes.json` route with `"sitemap": true`. Crawlers that don't run JavaScript, link previews and Google's first pass read real text instead of an empty `<div>`. The block holds only what the head tags already say. React's `createRoot` replaces it when the app mounts, so there's no hydration and no change to the build. Private (`nofollow`) pages get the heading without the links. Issue [#1559](https://github.com/getcommunityone/open-navigator/issues/1559). |
| Crawlable navigation | The header's Data Stories, Search and How It Works links and the home page's topic chips are real `<a href>` links (to `/stories`, `/search` and `/stories/<slug>`). A plain click still scrolls or switches in place. |
| Footer section links | Every page's footer has an **Explore CommunityOne** row of plain links to the main sections: Data stories, Topics, Places, Decisions map, Issues being decided, Nonprofits, Explore community data and Search (`web_app/src/components/footerLinks.ts`). Each is a `routes.json` route with `"sitemap": true`, which `footerLinks.test.ts` checks. Google reads site-wide links like these when it picks Sitelinks (#2192). |

Indexing rules: a story page for a state with no meetings on that topic, any path the app doesn't know, and the
private pages are served with `noindex`. The state page's canonical points to the story. State names come from
`web_app/src/data/seo/states.json`, which the server and the app share. On first load the app keeps the tags the server
wrote (`<meta name="seo-rendered">`) and only rewrites them on later in-app navigation. If the warehouse is down, the
server keeps serving the last good story list and retries at most once a minute.

To add a page to the sitemap, add it to `routes.json` with `"sitemap": true`, a distinct title and a description.
Detail pages keyed by warehouse ids (decisions, meetings) are left out until their ids are confirmed stable across
rebuilds.

## Story state pages are path URLs (#2216)

A story's state page is `/stories/<slug>/<state-slug>`: the state slug is the lowercase, hyphenated name from
`web_app/src/data/seo/states.json` (`alabama`, `new-york`, `district-of-columbia`). `?city=`, `?screen=` and the
reading's parameters stay in the query string.

- **Old links keep working.** `/stories/guns?state=AL` renders the same page; the app rewrites it in place to
  `/stories/guns/alabama` (StoryRoute, `canonicalStoryLocation` in `web_app/src/utils/storyPath.ts`), and the server's
  canonical for it is the path URL.
- **Same meta in both forms.** `api.seo.route_meta` reads the state from the path segment, else from `?state=`. A path
  segment that isn't a state is served as the story with no state, `noindex, follow`, canonical to the story. A state
  with no meetings for the story stays `noindex, follow` with the story as canonical, as before.
- **The sitemap lists the path URLs** only.
- **In the app**, the scope bar, the header's place pick and National toggle, and story links produce the path form.
  The story pages and the header read their place through `queryFormLocation`, so `/stories/guns/alabama` reads as
  `?state=AL` everywhere a scope is read.

## Owner checklist (needs the owner's Google account)

These steps need Google Search Console access for communityone.com, so an agent can't do them.

1. **Submit the sitemap.** In [Search Console](https://search.google.com/search-console), open the communityone.com
   property, go to **Indexing → Sitemaps**, enter `sitemap.xml` and press **Submit**. Come back a day later: the status
   should read **Success**, with a count of discovered pages for `sitemap-app.xml`. Remove any old entry for a sitemap
   that no longer exists.
2. **Test a live URL.** Use **URL Inspection** on `https://www.communityone.com/` and press **Test Live URL**. Then do the
   same for a story, such as `https://www.communityone.com/stories/guns`. Check that the page is reported as available
   to Google, that the rendered HTML shows the story's own title, and that the canonical Google picked is the URL you
   entered. Press **Request indexing** for each.
3. **Run the Rich Results Test.** Open the [Rich Results Test](https://search.google.com/test/rich-results) with the home
   page (expect Organization and Sitelinks search box / WebSite), a story page (expect Breadcrumbs) and a meeting page
   such as `/meetings/<id>` (expect Events). Fix anything it
   lists under errors; warnings for optional fields can wait.
4. **Check what Google has indexed.** Search `site:communityone.com`. The story pages and the main sections should show
   up with their own titles, not all with the home page's. It can take a few weeks after the sitemap is processed.
5. **Brand-name signals.** Sitelinks usually appear only when the site ranks first for its own name. A Discord bot at
   communityone.io currently holds the top result and the Knowledge Panel for "CommunityOne". The site now uses
   **CommunityOne Navigator** as the search term it owns (see
   [SEO brand disambiguation](../development/seo-brand-disambiguation.md)). Watch that query, not just "CommunityOne",
   under **Performance → Search results → Query**.
   - keep the Organization name exactly **CommunityOne** and the same logo everywhere (site, docs, social profiles);
   - put "CommunityOne Navigator" and `https://www.communityone.com` in the bio or website field of each official
     profile (LinkedIn, Facebook, Instagram, X, YouTube, GitHub);
   - add any new official profile to `sameAs` in `routes.json` and `index.html` (a test checks that the two match).

## Off-site checklist (owner's accounts)

Nothing in the repository can do these. They build the outside evidence that CommunityOne the nonprofit is a separate
entity from the Discord bot, which is what earns a Knowledge Panel and the top result.

1. **Wikidata item.** Create an item for the nonprofit at [wikidata.org](https://www.wikidata.org/wiki/Special:NewItem):
   label `CommunityOne`, alias `CommunityOne Navigator`, and a description that tells it apart, such as "U.S.
   nonprofit civic data organization". Add these statements, each with a reference (the IRS record on ProPublica's
   Nonprofit Explorer works for most):
   - instance of (P31): nonprofit organization;
   - country (P17): United States; headquarters location (P159): Tuscaloosa;
   - official website (P856): `https://www.communityone.com/`;
   - IRS Employer Identification Number (P1297): `42-2467803`;
   - logo image (P154), only if the logo is uploaded to Wikimedia Commons under a free license;
   - X username (P2002), LinkedIn company ID (P4264), Facebook ID (P2013), Instagram username (P2003), YouTube channel
     ID (P2397), source code repository URL (P1324).

   Wikidata allows a page about your own organization but expects you to say so: add a note on the item's talk page.
   When the item exists, add its URL (`https://www.wikidata.org/wiki/Q…`) to `sameAs` in `routes.json` and `index.html`.
2. **Candid (GuideStar) profile.** Claim the free nonprofit profile at [candid.org](https://candid.org/) for EIN
   42-2467803, with the same name, logo, mission and website. Candid's profile is one of the most widely copied
   nonprofit records.
3. **Civic tech directories.** List CommunityOne Navigator, with a link to `https://www.communityone.com/`, on the
   [Civic Tech Field Guide](https://civictech.guide/) and on GitHub "awesome civic tech" lists that accept pull requests.
   Add the GitHub topics `civic-tech`, `open-data` and `local-government` to the repository.
4. **Links from partners.** Ask the governments, universities and nonprofits we work with to link to the site by its
   name, "CommunityOne Navigator". Links that use the name do more for the brand than links that say "click here".
   Write about launches and data stories in places that link back: a blog, LinkedIn articles, local news.
5. **Google Business Profile (optional).** If the nonprofit has one, use the same name, website and logo.

## Checking it locally

```bash
curl -s http://localhost:8001/sitemap-app.xml | head
curl -s -H 'X-Original-URI: /stories/guns' http://localhost:8001/api/spa-shell | grep -E '<title>|canonical'
```

The second command needs a built frontend (`api/static/index.html`, from `npm run build` in `web_app/`).


## Checking the public homepage

The production nginx route serves existing frontend files directly and sends page URLs, including `/`, to FastAPI.
Check the response before JavaScript runs. Both commands should find the rendered heading and section links.

```bash
curl -fsS https://www.communityone.com/ | grep -Fq '<main data-seo-fallback>'
curl -fsS 'https://www.communityone.com/?state=GA' | grep -Fq '<main data-seo-fallback>'
```

---
title: Story link previews
description: How a pasted story link previews with its own topic, place and (later) the screen's headline, and why the server renders the tags rather than prerendered pages (#1939).
sidebar_label: Story link previews
---

# Story link previews (#1939)

A pasted link's preview card (iMessage, Slack, Facebook, LinkedIn, X) is built by a crawler that doesn't run
JavaScript. The story pages are a client-rendered app, so without help every story link previews with the site's
generic title.

## Decision (cloud worker 8, 2026-12-15): the server renders the tags

We keep the small server route that already exists for search engines (#1430) instead of prerendering pages per topic
and scope:

- **Route.** In production (the Hugging Face Space), nginx sends every app page to `@spa`, which proxies to
  `GET /api/spa-shell` with the page's own path in `X-Original-URI` (`.huggingface/nginx.conf`,
  `api/routes/seo.py`). `api.seo.route_meta()` builds the title, description, canonical, robots, `og:*` and
  `twitter:*` tags, and `render_index()` swaps them into the built `index.html`. `twitter:card` (`summary`) and
  `og:image` come from the shell.
- **Why not prerender.** A page per topic × state × city × screen is tens of thousands of files that go stale with
  each night's data; the route reads the same live catalog and copy files as the app and costs one cached request.
- **Same words in both places.** The server (`api/seo.py`) and the app (`web_app/src/utils/routeMeta.ts`) read the
  same `routes.json`, `story-copy.json` and `states.json`, and each has tests that pin the same titles.

## What a preview says

| Link | Title | Canonical | Indexed |
|---|---|---|---|
| `/stories/guns` | Gun control — Data story | itself | yes |
| `/stories/guns/alabama` (or `?state=AL`) | Gun control in Alabama — Data story | `/stories/guns/alabama` | yes, unless the state has no meetings for the story |
| `/stories/guns/alabama?city=Tuscaloosa` | Gun control in Tuscaloosa, Alabama — Data story | `/stories/guns/alabama` | no |

- **City (#1939).** `?city=` is named only with a real state, and only when it is shaped like a place name (letters,
  spaces, periods, apostrophes, hyphens; up to 40 characters), the same rule in `city_label()` and `cityLabel()`. It
  is not checked against the warehouse, which is why a city link is never indexed: its canonical stays the state page,
  and `og:url` is the shared city link so the preview card opens the city scope.
- **Description.** The place, then the story's lede: "Tuscaloosa, Alabama: …".
- **Cache.** nginx stores the rendered shell only for paths with no query or `?state=XX`; a `?city=` or `?screen=` link
  is rendered fresh each time.

## Still to build

- **The screen's headline.** `?screen=` should put the screen's real headline (the caption the app picks from
  `GET /api/topics/{topic}/caption-facts`, `web_app/src/utils/storyCaption.ts`) in the description. That needs the
  caption picker on the server, or the facts route returning the chosen sentence, so both say the same thing; until
  then the lede is used and nothing is made up.
- **An image per topic or place** (optional in the issue).

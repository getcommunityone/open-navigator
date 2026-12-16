---
sidebar_position: 61
title: SEO hubs, topics or committees
description: Whether crawlable hub pages that list a subject's records should be topic hubs or the committee (body) pages, the thin-content rule each needs, and what ships first (#2218).
---

# SEO hubs: topics or committees

**Issue:** [#2218](https://github.com/getcommunityone/open-navigator/issues/2218) (follow-up from #2206) ·
**Recommended:** 16 Dec 2026 (cloud worker 5), for the owner to confirm before the build.

## The problem

Another civic search site ranks for phrases like "Short Term Rental Working Group" with a hub page per subject that
lists every meeting, bill and statement tagged with it. A crawler that lands on our site finds a page per meeting,
decision, bill and body (#2206), and a story page per curated topic, but no single page that lists the records about
one subject.

## What we already have

| Surface | Route | Server title and description | In a sitemap | Records listed in the first HTML |
| --- | --- | --- | --- | --- |
| Body (committee, council, board) | `/bodies/<governing_body_id>` | Yes (`body_meta`): name, place, meetings on record, most recent date | Yes (`sitemap-bodies-<n>.xml`, every body with `meeting_count > 0`) | Up to 8 recent meetings, each linked |
| Topic story | `/stories/<slug>` and `/stories/<slug>/<state>` | Yes, from `story-copy.json` | Yes (`sitemap-app.xml`); a state URL only with at least `SITEMAP_STATE_MIN_MEETINGS` (25) linked meetings | No list; the story is drawn by JavaScript |
| Meeting, decision, bill | `/meetings/…`, `/decisions/…`, `/bills/…` | Yes | Yes | The item's own facts |

Code: `api/seo.py` (routes and stories), `api/seo_detail.py` (detail pages and their sitemaps),
`web_app/src/data/seo/routes.json`.

## The two options

### (a) Topic hubs from the topic registry

A new indexable page per registry topic (and per topic and state) that lists, in the first HTML, its linked
meetings, bills and decisions across governments.

- **For:** matches how people search an issue ("short-term rental rules"); one hub can gather many governments.
- **Against:** a registry topic is our label, not a name people type, so it competes with every news site for broad
  terms. Keyword-matched records drift off topic, and a hub of loosely matched records is the thin, low-trust page
  search engines demote. It needs a new route, new copy for every topic, and its own minimum count. The story pages
  already target the same terms, so a second page per topic would compete with our own story.

### (b) Committee pages (`/bodies/<id>`) as the hub

The existing body page becomes the hub: it lists the body's meetings and, where we have them, its decisions and the
topics it discussed, all in the first HTML.

- **For:** the example phrase is a body's own name; a working group, commission or board is exactly what people type
  and what nobody else has a page for. The route, server meta and sitemap already ship (#2206), so the change is a
  richer list and a minimum count, not a new surface. Every record listed belongs to the body by the meeting record,
  not by a keyword match, so the page is never padded.
- **Against:** it doesn't gather one subject across governments. A body with one or two meetings is thin.

## Recommendation

**Ship (b) first, and fold topics into the existing story pages later rather than add topic hubs.**

1. **Minimum record count.** A body page is indexed, and listed in `sitemap-bodies`, only with at least **3 meetings on
   record** (`meeting_count >= 3`, an environment setting like `SITEMAP_STATE_MIN_MEETINGS`). Below that it is served
   with `noindex, follow` and left out of the sitemap, as thin story-state pages already are. The number is a starting
   point: it keeps one-off and misfiled bodies out without dropping real committees that meet quarterly.
2. **Richer list.** The server HTML adds, after "Recent meetings", the body's most recent decisions (linked to
   `/decisions/<id>`), up to the same `MAX_LIST_ITEMS` (8). A section with no rows is left out; nothing is invented to
   fill it (`CLAUDE.md`, "No Fabricated Data").
3. **Real counts only.** The description keeps today's facts (meetings on record, first and most recent dates), read
   from `governing_body`. A count that isn't loaded is left out, never estimated.
4. **Topics later, on the story page.** When topic pages come next, the story URL that already ranks for the topic
   gets a server-rendered list of its linked meetings, under the same 25-meeting state rule, instead of a second page
   per topic.

## Thin-content rules, side by side

| Page | Indexed when | Otherwise |
| --- | --- | --- |
| Story, national | the story is live (registry or a curated topic with linked meetings) | `noindex, follow` |
| Story, one state | the state has linked meetings; in the sitemap only with 25 or more | `noindex, follow`, canonical to the story |
| Body (recommended) | `meeting_count >= 3` | `noindex, follow`, out of the sitemap |

## Contract for the build (once confirmed)

- Route: `/bodies/<governing_body_id>` (unchanged). No new route.
- Setting: `SITEMAP_BODY_MIN_MEETINGS` (integer, default 3), read by `api/seo_detail.py`; the `bodies` sitemap query
  becomes `WHERE meeting_count >= :min`, and `body_meta` returns `noindex, follow` below it.
- Server HTML: a "Recent decisions" section from `public.event_decision` for the body's meetings (joined the way
  `DECISION_SQL` already does, `event_decision.c1_event_id = event_meeting.c1_event_id`, then `meeting_body` on
  `event_meeting_id` to the body), at most 8, newest first, each linking to `/decisions/<event_decision_id>`.
- Tests in `tests/test_seo.py`: a body below the minimum is `noindex` and absent from the sitemap; one at the minimum
  is indexed; an empty decisions list adds no section.

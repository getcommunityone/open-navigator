---
title: Top navigation decision
description: The site header has three items, Your Town, Data Stories and Search, each opening its own page; How it works is in the footer.
---

# Top navigation decision

Issue [#1880](https://github.com/getcommunityone/open-navigator/issues/1880), from the outside usability review in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.
The whole proposed site is on the [site map](./site-map.md).

## Decision of 16 December 2026 (#4138)

The owner's usability brief replaces the three items below. The header is now:

| Header item | Opens | Was |
|---|---|---|
| **Your Town** | `/your-town`, then the town's page | a section of home |
| **Data Stories** | `/stories` | a section of home |
| **Search** | `/search` | a magnifying glass that scrolled home |

- **How it works moves to the footer** and to "How we know" at the foot of home. It answers a question a reader has later,
  not one they arrive with.
- **The header's filters button is gone.** Search has its own Filters button beside its box, so the header had two ways to
  open one drawer.
- **The row of topics shows on home, story and topic pages only** (`showsTopicRow`), and not on a phone's home page, where
  it had room for one topic.
- **A phone has the same items, plus Home, in a bar at the bottom of the screen** (`PhoneNav`). A story hides it, because it
  has its own bar there.

The rest of this page is the earlier decision, kept as a record. "No Open data item" and "Your town, not Our town" still hold.

## The header on 8 December 2026

`web_app/src/components/SiteHeader.tsx` shows three items named by task: **Data stories** (`/stories`),
**Your town** (`/#places`) and **How it works** (`/#how-it-works`). The Data explorer is in a separate section of
the profile menu, by the owner's decision in #672.

Rename shipped in [#2651](https://github.com/getcommunityone/open-navigator/issues/2651) (2026-12-14).

## Decision of 8 December 2026

Keep three items, named by the reader's task:

| Header item | Goes to | Change |
|---|---|---|
| **Your town** | `/#places` | Rename from "Places" |
| **Data stories** | `/stories` | None (sentence case) |
| **How it works** | `/#how-it-works` | None (sentence case) |

- **No "Open data" item.** The Data explorer and developer pages stay in the profile menu (#672).
- **No "My money and help" item.** The tax estimate and help tools are reached from a town's page, where they are about
  that town. They get a header item only once they serve every town.

- **"Your town", not "Our town" (owner, 2026-12-16, #4213).** The weekly newsletter is named Our Town Weekly, but the header
  speaks to the reader and matches the "Find your town" button. "Our town" there could mean CommunityOne's own town.
  - 2026-12-23, #5131 (applied by an agent, not a new owner decision): the town masthead eyebrow, document title and
    Home's town link now say `Your Town` like the header, and the newsletter button on Home and on town pages says
    `Get Our Town Weekly`. Town front pages follow the target sitemap (item D, #5104): `Top stories` + `Coming up`, with
    date tiles instead of the same chamber placeholder photo on each `Coming up` card.

## Why

The review suggested four areas. The header already has three, and the two areas it would add either undo an owner
decision (#672) or point at tools that don't yet work everywhere. A rename makes the existing items read as tasks
without adding a control (`AGENTS.md`, UX: simple first).

The rename is [#2651](https://github.com/getcommunityone/open-navigator/issues/2651).

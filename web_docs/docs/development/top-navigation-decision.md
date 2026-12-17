---
title: Top navigation decision
description: The site header keeps three task-named items (Your town, Data stories, How it works); open data stays in the profile menu.
---

# Top navigation decision

Issue [#1880](https://github.com/getcommunityone/open-navigator/issues/1880), from the outside usability review in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.
The whole proposed site is on the [site map](./site-map.md).

## Today

`web_app/src/components/SiteHeader.tsx` shows three items named by task: **Data stories** (`/stories`),
**Your town** (`/#places`) and **How it works** (`/#how-it-works`). The Data explorer is in a separate section of
the profile menu, by the owner's decision in #672.

Rename shipped in [#2651](https://github.com/getcommunityone/open-navigator/issues/2651) (2026-12-14).

## Decision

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

## Why

The review suggested four areas. The header already has three, and the two areas it would add either undo an owner
decision (#672) or point at tools that don't yet work everywhere. A rename makes the existing items read as tasks
without adding a control (`AGENTS.md`, UX: simple first).

The rename is [#2651](https://github.com/getcommunityone/open-navigator/issues/2651).

---
title: How it works pages
description: The reader guides at /how-it-works, what each one covers, the rules for their words, and how to add one.
sidebar_label: How it works pages
---

# How it works pages

The reader-facing guides ([#4239](https://github.com/getcommunityone/open-navigator/issues/4239)), step 7 of the
[Site map](./site-map.md). `/how-it-works` lists them and each has its own address, `/how-it-works/:guide`. An address that
isn't a guide says so and links back to the list.

| Guide | Covers | Where the rule lives |
|---|---|---|
| `data-stories` | Reading a story, its map and its actions | [Data stories](../guides/data-stories.md) |
| `your-town` | A town's pages and following it | [Your town pages](./your-town-pages.md) |
| `search` | Searching and filtering | [Search](../guides/unified-search.md) |
| `sources` | Where the records come from | [Data and citations](../data-sources/citations.md) |
| `counting` | For and against, divided, rising and falling | [Topic questions rule](./topic-questions-rule.md), [Trend measures](./trend-measures.md) |
| `ai` | What AI does here and what it can get wrong | [How we use AI](./ai-overview.md) |
| `coverage` | What we don't have and how to read a gap | `AGENTS.md`, "UX: simple first" |
| `editorial-standards` | Proof, both sides, people's privacy, corrections | `AGENTS.md`, [Privacy and data ethics](./privacy-and-data-ethics.md) |
| `questions` | Short answers to first questions | The pages it links to |

## Rules for the words

- Say only what the site does today, or a rule already written down. Nothing here makes a new policy.
- No counts of meetings or places: they change, and the pages that show them count live.
- Where a guide gives a number from a rule (5 residents, 30%, 20 recorded meetings), `HowItWorks.test.tsx` checks it against
  the constant the code uses. Change both together.
- Each guide ends in one action.

## Adding a guide

Add it to `GUIDES` and to a group in `web_app/src/pages/howitworks/guides.tsx`, then add its address, title and the same
summary to `web_app/src/data/seo/routes.json` (search engines read that file). The test fails when any of these is missing.

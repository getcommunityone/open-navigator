---
title: Data stories changes
description: One page per change to the data stories, the home story map and their cards, from 9 December 2026. How to add one.
---

# Data stories changes

Each change to the data stories, the home story map or their cards gets its own page here, added in the same pull request as the change ([#2488](https://github.com/getcommunityone/open-navigator/issues/2488)). Changes up to 8 December 2026 are the dated lines in [Data stories](../data-stories.md).

## How to add one

Add one file to this folder in your pull request:

- **Name:** `yyyy-mm-dd-<issue>-<slug>.md`, lowercase kebab-case, for example `2026-12-09-2490-site-card-on-the-right.md`.
- **Frontmatter:** `title` (what changed, in a few words) and `description` (one sentence).
- **Body:** what a reader now sees, in plain words, and a link to the issue. Don't write a raw angle-bracket word such as a placeholder in pointy brackets: MDX reads it as a tag and the docs build fails.

Never edit another change's page to add yours. One file per change is what keeps pull requests from conflicting. Why: [Change notes, one file per PR](../../development/change-notes-one-file-per-pr.md).

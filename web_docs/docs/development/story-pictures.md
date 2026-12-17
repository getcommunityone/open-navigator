---
title: Story pictures
description: The set of drawings that go with stories and topics, how a story gets its drawing, and how to add one.
sidebar_label: Story pictures
---

# Story pictures

Every story in Top stories has a picture, on the home page and on a town's front page
([#4347](https://github.com/getcommunityone/open-navigator/issues/4347)). The owner asked for a standard set on
December 17, 2026, and agreed the style from samples.

## The rules

- **Drawings, never stock photos.** A stock photo of a bar beside a story about a local brewery would look like that brewery.
  A drawing can't be mistaken for the real place.
- No people, no words, no real logos, no flags, and no religious or party symbols. Nothing that looks like data: the money
  picture shows a bill and coins, not a chart.
- One palette and one style, 1200 by 675, as SVG files in `web_app/public/story-pictures/`. They are 1 to 30 KB each and load
  nothing from outside.
- They are decoration. They have no alt text, because the headline already says what the story is about.
- A real picture comes first. On a town's front page the lead story keeps its meeting's video still, and a town's banner
  keeps its real photo ([Wikimedia place photos](../data-sources/wikimedia-place-photos.md)).

## How a story gets its drawing

`storyPicture()` in `web_app/src/utils/storyPictures.ts` picks one, in this order:

1. A meeting gets the council room.
2. A decision goes by the words in its own title, the most specific first: a data center before zoning. Street names and
   phrases such as "industrial park" are taken out before the title is read. The summary is not read, because it
   mentions things the story isn't about.
3. If the title names nothing, it goes by the broad subject our reading gave the decision. That is `event_decision.primary_theme`,
   served as `subject` on each line of `GET /api/editions/{jurisdiction_id}/{week_start}`.
4. If neither matches, it gets city hall.

The rules were checked on the 11,370 decisions in the weekly editions on December 17, 2026, by reading a sample of titles for
each drawing. A match is a best guess, so a drawing can still be a little off.

## Topics and questions

Since [#4359](https://github.com/getcommunityone/open-navigator/issues/4359) these pages show the drawings too:

| Where | What it shows |
| --- | --- |
| Browse Topics (`/browse-topics`) | A small tile for each topic: its drawing, name and number of meetings |
| Browse Questions (`/policy-questions`) | A small tile for each main question. "All questions" has the council room |
| A question's page (`/policy-question/{id}`) | The question's drawing beside its heading, above it on a phone |

- **A topic** has its own entry in `TOPIC_PICTURES`. Close topics share a drawing: speed bumps, road diets and sidewalks all use
  the street. A test fails when a new topic in `curated_topics.csv` has no drawing. `topicPicture()` gives an older theme one by
  its name.
- **A question** goes by its own words, then its theme (`questionPicture()`), because most questions have no curated topic. The
  rules were read against all 94 questions on December 17, 2026.
- **The picture never takes a side.** A question about immigration gets city hall, even though its theme is public safety: a police
  badge would say something the question doesn't.
- A topic's data story (`/stories/{slug}`) is a full-screen map, so it has no drawing. Decision cards keep their real video still.

## Adding a drawing

1. Save the SVG in `web_app/public/story-pictures/`, following the rules above.
2. Add its name to `STORY_PICTURES`, and the words or topics that use it.
3. Run `npx vitest run src/utils/storyPictures.test.ts` in `web_app/`.

---
title: Story pictures
description: The pictures that go with stories and topics, the story card, how a story gets its picture, and how to add one.
sidebar_label: Story pictures
---

# Story pictures

Every story in Top stories is a card: a large picture with the subject, headline and facts over it. It shows on the home page
and on a town's front page ([#4347](https://github.com/getcommunityone/open-navigator/issues/4347),
[#4369](https://github.com/getcommunityone/open-navigator/issues/4369)). The owner chose the card design from a mock-up and asked
for photo-quality pictures, made with Gemini, on December 17, 2026. They replace the flat drawings made earlier that day.

## The rules

- **Say they are made with AI, in the credit.** They look like photos, so without it a reader could take the bar for the real
  one. Each story card carries its credit in the bottom-right corner, the way a town's real photo does
  ("Photo: Editor B, CC BY 2.0, via Wikimedia Commons"): "AI illustration, CC0, via Google Gemini" (`PictureCredit`,
  [#4788](https://github.com/getcommunityone/open-navigator/issues/4788)). "AI illustration" links to
  [Where the pictures come from](#where-the-pictures-come-from) and "CC0" to the licence. Small tiles have no room on the
  picture, so a page of tiles, and a question's page, carries one line instead (`PictureNote`): "Pictures: AI illustrations,
  CC0, via Google Gemini", with the same links. When only one tile's picture is ours, the line names that tile (Home: "Weekly
  email picture: AI illustration, CC0, via Google Gemini"), so a real photo beside it isn't taken for a drawing
  ([#5552](https://github.com/getcommunityone/open-navigator/issues/5552)). This replaced the line "Pictures are illustrations made with AI, not photos
  of real places." on December 19, 2026, at the owner's request.
- **Never a real place or person.** The prompt asks for an ordinary small town, with no people, words, logos, flags, and no
  religious or political symbols. Look at each new picture before it goes in.
- **A meeting with no recording gets one in a row of cards** ([#5824](https://github.com/getcommunityone/open-navigator/issues/5824)).
  In the swipe rows on a place's home page (Latest meetings, Disputed decisions), a card with no video shows the picture its
  title names, with none repeated in the row, and one line under the row carries the credit. A card with a video keeps its still.
- Nothing that looks like data: the money picture shows a calculator and coins, not a chart.
- They are decoration. They have no alt text, because the headline already says what the story is about.
- A real picture comes first where we have one: a town's banner keeps its real photo
  ([Wikimedia place photos](../data-sources/wikimedia-place-photos.md)), and decision cards keep their video still.

## Where the pictures come from

Each picture is made by Google's Gemini image model (`gemini-3.1-flash-image`) from a written scene, by
`python -m llm.gemini.story_pictures` (see "Adding a picture"). The scene for each picture is in `SCENES`, and the style every
picture shares is in `STYLE`, in `packages/llm/src/llm/gemini/story_pictures.py`. No picture shows a real place or person.

**They are free to use: CC0.** A picture made by a model, with no human author, has no copyright in the US: the U.S. Copyright
Office registers only works a person made, and the D.C. Circuit agreed in *Thaler v. Perlmutter* (2025). Google's terms for
its generative AI don't claim ownership of what its models make. So there is nothing to license under CC BY, which needs a
copyright to attach to. We mark the pictures
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) instead: anyone may use them for anything, and we give up any
rights we might hold in them. Google says Gemini adds an invisible SynthID watermark to every picture it makes, so they can be
told apart from photos.

## The card

`StoryCard` (`web_app/src/components/place/StoryCard.tsx`) holds only what the record says: the subject (or "Public meeting"),
the headline, then the body, outcome, votes and date. The whole card opens the story.
The small subject label is shown in capitals, at the owner's request; its text stays in sentence case for screen readers.

| Stories that week | Town front page | Home page |
| --- | --- | --- |
| 3 | One large card, two below it | One large card, two stacked beside it |
| 2 | Side by side | Side by side |
| 1 | Full width | Full width |

On a phone they stack. The lead story no longer shows its video still or summary; both are on the story's own page.

The pictures are kept light enough to see into (#4384, after the owner found them "awfully dark"). When a picture is made,
one darker than 100 on a 0 to 255 scale is lifted in its midtones until it reaches 100; black and white stay where they are,
so lamps don't burn out. A light shade runs across the whole card, and a stronger one sits behind the words only, as tall as
they are. White words must stay readable on every picture, at least 4.5 to 1: measured with the real styles over all 35
pictures, at card widths of 315, 358, 544 and 1104 pixels, on December 17, 2026, the lowest was 5.8 to 1.

Pointing at a card brings its picture a little closer and eases the shade off, and both go back when the pointer leaves. The
town banner does the same. With reduced motion set, nothing fades or zooms.

## How a story gets its picture

`storyPicture()` in `web_app/src/utils/storyPictures.ts` picks one, in this order:

1. A meeting gets the council room.
2. A decision goes by the words in its own title, the most specific first: a data center before zoning. Street names and
   phrases such as "industrial park" are taken out before the title is read. The summary is not read, because it
   mentions things the story isn't about.
3. If the title names nothing, it goes by the broad subject our reading gave the decision. That is `event_decision.primary_theme`,
   served as `subject` on each line of `GET /api/editions/{jurisdiction_id}/{week_start}`.
4. If neither matches, it gets city hall.

The rules were checked on the 11,370 decisions in the weekly editions on December 17, 2026, by reading a sample of titles for
each picture. A match is a best guess, so a picture can still be a little off.

## Topics and questions

Since [#4359](https://github.com/getcommunityone/open-navigator/issues/4359) these pages show the pictures too:

| Where | What it shows |
| --- | --- |
| Browse Topics (`/browse-topics`) | A small tile for each topic: its picture, name and number of meetings |
| Browse Questions (`/policy-questions`) | A small tile for each main question. "All questions" has the council room |
| A question's page (`/policy-question/{id}`) | The question's picture beside its heading, above it on a phone |

- **A topic** has its own entry in `TOPIC_PICTURES`. Close topics share a picture: speed bumps, road diets and sidewalks all use
  the street. A test fails when a new topic in `curated_topics.csv` has no picture. `topicPicture()` gives an older theme one by
  its name.
- **A question** goes by its own words, then its theme (`questionPicture()`), because most questions have no curated topic. The
  rules were read against all 94 questions on December 17, 2026.
- **The picture never takes a side.** A question about immigration gets city hall, even though its theme is public safety: a police
  badge would say something the question doesn't.
- A topic's data story (`/stories/{slug}`) is a full-screen map, so it has no picture. Decision cards keep their real video still.

## Adding a picture

1. Add its name to `STORY_PICTURES` with the words or topics that use it, and its scene to `SCENES` in
   `packages/llm/src/llm/gemini/story_pictures.py`.
2. Make it. This is a paid call, so it needs the owner's yes and the month's budget figures first
   ([LLM spending budget](./llm-spending-budget.md)). One picture is $0.067 at list price; our log counts it as about $0.09.

   ```bash
   LLM_BUDGET_USD_STORY_PICTURES=1 python -m llm.gemini.story_pictures --only <name> --max-usd 1 \
       --originals data/cache/story_pictures/gemini --out web_app/public/story-photos
   ```

   It writes two files, lifted as described in "The card": `<name>.webp` (1344 pixels wide) for cards and `<name>-400.webp`
   for tiles. The bought original stays in
   `data/cache/`, so running it again costs nothing. Delete the original to have it made again.
3. Look at it: no people, words or symbols, nothing bent out of shape, and dark enough at the lower left for the words.
4. The `.webp` files are in Git LFS, because the site deploy drops other binary files. Run `git lfs push origin <branch>` before
   `git push`, or GitHub refuses the push.
5. Run `npx vitest run src/utils/storyPictures.test.ts` in `web_app/`.

The earlier drawings in `web_app/public/story-pictures/` are no longer used.

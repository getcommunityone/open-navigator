---
title: News opinion layer plan
description: Plan for tagging local opinion pieces (editorials, op-eds, columns) for or against on the seven topic-map topics, from the news we already land, with a quote checked word for word, and showing them on the topic maps only where they exist. Sources, coverage, cost and what waits for the owner's yes.
---

# News opinion layer plan

Issue: [#3196](https://github.com/getcommunityone/open-navigator/issues/3196) (story MAP-3.1). Status: **plan, waiting
for the owner's yes.** Nothing here has been run, paid for or served.

Opinion polls, the other half of #3196, have their own page and are already being built:
[State opinion polls on the topic maps](state-opinion-polls.md) (#3444). This page covers news only.

## In one paragraph

We already land local news headlines from publisher feeds and from the owner's Google News pastes. This plan picks out
the **opinion pieces** among them (editorials, op-eds, columns), asks Claude Haiku 5.5 whether each one argues for or
against the topic's question, keeps the answer only when the quote it gives is found word for word in the text we
hold, and shows those pieces on the topic map where they exist. A place with no opinion piece stays plain. It costs
cents, not dollars, because we only send headlines, the publisher's summary and the sentences we already keep.

## What we have today

Facts from the issue (local warehouse, 2026-12-11) and the repository seeds:

- `public.news_story` held 135 stories: 76 on data centers, 15 on license-plate readers, 1 to 5 on each other topic.
  3 were in Alabama, none of them on data centers.
- No story carries an opinion or stance tag.
- Sources that feed it ([News and podcasts linked to topics](news-podcast-linking-design.md),
  [News refresh from a Google News paste](news-paste-refresh.md)):
  - GDELT, loaded every night (#1672, #1682);
  - news sitemaps of the outlets in `dbt_project/seeds/news_outlet.csv` (47 outlets, 13 of them in Alabama), loader
    built in #1683 but **not yet run** against the outlets;
  - RSS feeds in `dbt_project/seeds/local_news_feeds.csv` (50 feeds, 15 in Alabama);
  - stories pasted by a person from Google News (#3199). We never query Google.
- The seven topics are the active rows of `dbt_project/seeds/topic_activation.csv` decided on 2026-12-06 and 07: data
  centers, license-plate readers, short-term rentals, homelessness and shelters, traffic safety, access to health care,
  jobs and workforce. (Entertainment was added on 2026-12-15, #3770; it can join once the first seven work.)

## Sources

No new kind of source is needed. Every source keeps the rules of
[News and podcasts linked to topics](news-podcast-linking-design.md#rules-every-loader-obeys): publisher channels only
(RSS, Atom, news sitemaps), robots.txt and terms per host, no search engine pages, no paywall or login, `open-navigator`
as the user agent, a 403 or 429 means stop.

1. **News sitemaps and RSS of local outlets** (the seeds above). This is where most opinion pieces will come from.
   Before the first run, add outlets for the states the topic maps light up most, starting with Alabama's daily papers
   and TV stations that are not in the seed yet. Each new outlet gets its robots.txt and terms checked and dated in the
   seed, as today.
2. **GDELT**, already nightly. It gives national reach but marks few pieces as opinion, so it adds little here.
3. **Google News pastes** by a person, for a topic and state where the feeds find nothing.

Not used: any site whose terms forbid automated collection (an editor may add the link by hand), and
americansentiment.com and prophecygov.com, which are never fetched.

## Which stories get a read

Only **opinion pieces**, found by code rules, no AI:

- a Google News sitemap entry whose `news:genres` says `OpEd`, `Opinion` or `Blog`;
- a URL whose path has an opinion section: `/opinion/`, `/opinions/`, `/editorial/`, `/editorials/`, `/op-ed/`,
  `/columns/`, `/commentary/`, `/letters/`;
- an RSS feed the seed marks as an opinion feed (a new `feed_section = 'opinion'` value in `local_news_feeds.csv`).

News reports are not tagged: a report that quotes both sides is not an opinion, and tagging it would put words in the
reporter's mouth.

**Letters to the editor** are written by private residents. They may be tagged, but the served row shows the outlet
and date only, never the writer's name, and the quote goes through the same redaction as a meeting excerpt
([Privacy and data ethics](privacy-and-data-ethics.md), [People in meetings](people-claim-and-privacy.md)). An op-ed by
a public official may name its author.

## How a read works

- **Model:** Claude Haiku 5.5 through the Batch API (the owner's rule for text passes), versioned prompt and output
  schema in `packages/llm`, like the other Claude reads.
- **What it reads:** the headline, the publisher's own summary and the matched sentences that `bronze_news_item`
  already keeps. We don't fetch or store the full article ([rules](news-podcast-linking-design.md#rules-every-loader-obeys)).
  This limits what the read can see, so many pieces will come back `unclear`; that is the honest answer when the
  summary doesn't say.
- **What it answers,** per story and topic question (the same question slugs as the comment sides on the topic maps):
  `for`, `against`, `mixed` or `unclear`, plus one quote that shows it.
- **The quote is checked word for word** in code against the text we sent. If it isn't found, the answer is dropped to
  `unclear`. No answer is kept without a matching quote.
- **Checked against known answers** before the full run: a set of about 50 pieces tagged by a person, with the
  agreement rate written on this page. Not checked by asking another model.

## Contract

| Layer | Relation | Grain and keys |
|---|---|---|
| bronze | `bronze.bronze_news_story_opinion_claude` | One row per read: story id, question slug, `stance`, `quote`, `quote_found` (boolean), prompt version, model, batch id, read time. |
| staging | `stg_claude__news_story_opinion` | One row per story and question, the latest read. |
| marts | `news_story_opinion` (served as `public.news_story_opinion`) | One row per story and question where `quote_found` and `stance` is `for`, `against` or `mixed`. PK (`news_story_id`, `question_slug`); FK `news_story_id` → `news_story`. Carries `state_code`, `state`, `jurisdiction_id` and the story's `url` so every row links back to its source. |

The names may still change when the work starts; any change gets a dated line on #3196.

## On the topic maps

Following "One thing at a time" and "No colour without data" in `AGENTS.md`:

- A **News opinion** choice next to Comments and Survey. Picking it shades only the states (or counties, in a state)
  that have at least one tagged opinion piece on the topic, by the count of pieces for and against. A place with none
  stays plain, with "No opinion pieces found".
- The title states a plain size ("12 opinion pieces on data centers in Alabama"), never a rise or fall: our news
  coverage grows with every outlet we add, so counts over time would measure us, not the place
  ([trend measures](trend-measures.md)).
- Hover or tap lists the pieces: outlet, date, headline linked to the publisher, the quote with the stance.
- The choice is hidden on a topic with no tagged piece anywhere.

## Expected coverage

Not measured yet, and not guessed here. What we know: 135 stories in all, 3 in Alabama (2026-12-11), and the sitemap
loader, which should add the most local stories, has never run against the outlets. So the first step measures it:

1. Run the sitemap and RSS loaders once on the owner's machine (they crawl, so not from a cloud session).
2. Count, per topic and state, the stories and how many of them are opinion pieces by the rules above.
3. Write those counts here before asking for the paid read. If Alabama still has almost no opinion pieces, the layer
   waits for more outlets rather than going live nearly empty.

## Cost

Haiku 5.5 batch prices, from `packages/llm/src/llm/usage/prices.yaml` (read 2026-11-24): $0.05 per million input
tokens, $0.005 cached, $0.25 per million output tokens.

Assumed per piece: about 500 tokens of headline, summary and sentences, about 2,000 tokens of cached instructions, and
about 150 tokens of answer. That is roughly $0.00007 a piece, or **about 7 cents per 1,000 pieces**. Even all 135
stories we hold today, read as if every one were an opinion piece, would cost about 1 cent.

These are estimates from assumed token counts, not a measured run. The first batch reports its real cost from the
usage log (`llm.usage`, `data/logs/llm_usage/`), and this page is updated with it.

**Proposed cap: $1** for the first full run on the seven topics, with the run stopping at the cap.

## Steps and who does what

| Step | What | Who | Needs the owner's yes |
|---|---|---|---|
| 1 | Run the sitemap and RSS loaders once; count opinion pieces per topic and state; write the counts here | Owner's machine | No (free, an approved crawl) |
| 2 | Opinion-piece rules in dbt; prompt, schema and word-for-word check in `packages/llm`; tests on recorded fixtures | Agent | No |
| 3 | Tag about 50 pieces by hand and check the read against them | Owner or agent, then reviewed | No |
| 4 | The paid run, with the cap | Owner starts it | **Yes, with the cap** |
| 5 | `news_story_opinion` mart and the News opinion choice on the topic maps | Agent | No (shows only real rows) |

## What the owner decides

1. Go ahead with step 4, and whether $1 is the right cap.
2. Whether letters to the editor are included (shown without the writer's name) or left out.

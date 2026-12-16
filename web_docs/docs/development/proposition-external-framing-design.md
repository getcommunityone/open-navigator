---
title: Proposition external framing check (news and Reddit)
sidebar_label: Proposition external framing
description: Checking the v4 topic propositions against how news and Reddit frame each local debate, for alignment and wording.
---

# Proposition external framing check (news and Reddit)

Issue [#2107](https://github.com/getcommunityone/open-navigator/issues/2107), part of the v4 proposition epic
[#1788](https://github.com/getcommunityone/open-navigator/issues/1788). Status: **design, for the owner's approval.**

## Why

The v4 propositions in `packages/llm/src/llm/typesafe/propositions.py` (`PROPOSITIONS`, keyed by topic) are written by
us. Jev then reads every meeting against them. If a proposition misses a side people actually argue, or uses words
residents don't use, the readings are precise answers to the wrong question. This check compares our propositions with
how the debate is framed outside meetings, before and while the readings run.

Two questions per topic:

1. **Alignment.** Do the propositions cover the positions people take? A large share of on-topic items that fit no
   proposition means a side is missing. The Flock camera debate, for example, is often about data sharing with
   federal agencies, not about installing cameras at all.
2. **Wording.** Do our verbs and nouns match public vocabulary? "License plate readers" vs "Flock cameras",
   "homeless encampments" vs "camping rule", "data center" vs "hyperscale campus".

## Sources

| Source | What we keep | Access | Status |
|---|---|---|---|
| News (GDELT) | Title, snippet, outlet, URL, published time: verbatim | Already loaded: `bronze.bronze_news_item` (4,465 items on 2026-12-06), from session bd's news pipeline | Available now |
| Reddit | Post title, self-text, subreddit, permalink, score, created time. **No usernames, no comments' authors, no profile data** | Official Reddit Data API with an app the owner registers. Identifies as `open-navigator`, honours the rate limit, stops on 403/429 | Needs the owner's Reddit app (below) |

Both sources are public writing about public policy. Following AGENTS.md (Privacy and data ethics):

- Nothing ties a stance to a person, and no usernames are stored.
- Quotes are used only as internal evidence for a wording change. They're never shown on the site from this check.
- Sensitive traits are never inferred.

Reddit is read only through its API and within its terms; no scraping of reddit.com pages.

## Method

### Leg 1: vocabulary and coverage, deterministic and free

For each topic:

- **On-topic items.** Select news items and Reddit posts with the topic's existing keyword set (the same curated
  keywords that link meetings to topics).
- **Vocabulary.** Count the noun and verb phrases in titles and snippets. Report the top phrasings next to the
  proposition text, flagging phrasings that appear often but are absent from the proposition and its keywords.
- **Coverage.** For each proposition, the share of on-topic items containing its verb phrase or its synonyms.

The output is a per-topic table with quoted examples. No model is called.

**Built (2026-12-15): the report logic.** `llm.typesafe.external_framing.framing_report(topic_slug, props, items,
keywords)` takes a topic's propositions, its curated keywords and the items (`title` plus `snippet` or `selftext`).

- **On-topic:** an item hits one of the keywords, through the same `keyword_pattern` meetings use.
- **Vocabulary:** the top two- and three-word phrases by the number of items they appear in. A phrase never starts or
  ends with a stopword, contains no number, and must appear in at least 2 items. It is flagged
  `absent_from_propositions` when none of its words (by stem) is in any proposition's verb phrase or item, or in the
  topic's keywords. Each phrase has one quoted example.
- **Coverage:** per proposition, the share of on-topic items that contain every key word of its verb phrase. Key words
  are stems, without stopwords, policy verbs (approve, allow, ban …) or `{slots}`. The share is null when there are no
  on-topic items.

Still to do: the runner over `stg_news_item`, which writes the per-topic report. This needs the warehouse.

### Leg 2: stance coverage, Jev, paid and optional

For a capped sample of on-topic items, Jev answers, per proposition: does this item argue **for**, **against**, or
**neither** (the same yes/no style the readings use). Items that are "neither" for every proposition but are clearly
on topic are the **uncovered** share. A high uncovered share is the signal that a side is missing.

- This is the same cost class as the headline screen, a fraction of a cent per item. A dry run prints the estimate,
  and the run starts only on the owner's yes, with a dollar cap. Spend shows on the Spend panel (#2072, #2073).
- Jev can't write text. It only labels.

### Leg 3: proposals, reviewed by a person

From legs 1 and 2, draft:

- **wording changes** for a proposition (a verb or noun swap, with the evidence counts);
- **missing propositions** (a side seen in at least N items with no proposition).

They go as issues for the proposition owner. **Nothing changes a live proposition automatically.** Changing a
proposition's text changes its `QUESTION_VERSION`, which re-reads meetings, so each change is a deliberate, costed
decision.

## Outputs

- `bronze.bronze_reddit_post`: PK `post_id`; topic_slug, subreddit, title, selftext, permalink, score,
  created_utc, fetched_at.
- `gold.proposition_external_framing`: grain (topic_slug, proposition_slug, source), with on_topic_items,
  matching_items, uncovered_items (leg 2), top_unmatched_phrases (array) and evidence_urls. Gold only; admin data.
- A per-topic review page for the owner (artifact or batch-jobs panel), showing each topic's propositions beside the
  public phrasings.

## What a change costs, and where to start

These constraints come from the proposition owner (session 3c, 2026-12-06).

- **Each change has a cost.** A wording change alters `question_version(prop)`, so that proposition's meetings must
  be re-read (paid, owner's yes). The known-answer fixtures' versions must be updated and the check re-run. And the
  newest wording becomes current at once, so a partial re-read shrinks the maps (#2089).
  **Proposals are batched per topic and priced with their re-read.**
- **Wording is user-visible.** The map's Question menu shows `verb_phrase` as the public label (#2080), so wording
  changes also change what visitors read.
- **Start with the topics that have no readings yet,** where reshaping is free: budget, taxation, zoning, housing,
  water/sewer.
- **The 10 topics already read and checked** (data centers, homelessness, traffic safety, parks funding, bike lanes,
  guns, short-term rentals, pickleball, license-plate readers, water fluoridation) get a report only. Any change there
  is a separately costed decision.
- **Leave homelessness p1, p2 and p5 alone** until their in-progress re-read is done.

The registry is read in code (`llm.typesafe.propositions.PROPOSITIONS`: slug, topic_id, verb_phrase, item, excludes,
notes, kind); there's no registry table. Existing readings are in `public.proposition_meeting_reading`, and the
known-answer check results in `stg_jev__proposition_validation`.

## Order of work

1. **Leg 1 on news,** for the 5 unread topics first, then a report on the 10 read topics. Free; available now.
2. **The Reddit loader,** after the owner registers a Reddit app (script type) and puts `REDDIT_CLIENT_ID`,
   `REDDIT_CLIENT_SECRET` and `REDDIT_USER_AGENT=open-navigator/<version>` in `.env`. Then leg 1 on Reddit.
3. **Leg 2,** on the owner's yes, with a cap.
4. **Leg 3 issues.**

## Owner action: Reddit app

1. Sign in at reddit.com/prefs/apps with the CommunityOne account.
2. Choose "create another app", type **script**, name `open-navigator`, with any redirect URI (for example
   `http://localhost:8080`).
3. Copy the client id (under the app name) and the secret into `.env`, never into git.

## Open questions

- Which subreddits per place: city subreddits only (r/tuscaloosa), or state and national (r/urbanplanning) too?
  The proposal: city and state subreddits for alignment, and national ones only for wording.
- How many items per topic are enough to propose a missing proposition? The proposal: at least 20 uncovered items
  across two or more places.

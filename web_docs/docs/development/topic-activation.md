---
title: Topic activation
description: How the active flag decides which curated topics the site shows, and how to switch one on.
---

# Topic activation

Issue #2100. A curated topic can be switched on or off. A topic that is off is called inactive.

## What the flag does

The file `dbt_project/seeds/topic_activation.csv` lists the topics that are published. A curated topic is active only
when it has a row with `active` set to `true`. A topic that is not listed, or is listed as `false`, is inactive.

An inactive topic is left out of the topic pills, Browse Topics, the home topic switcher, the story lists, the story
sitemap and the year-over-year view. Its story page (`/stories/<topic>`) says "This topic isn't published yet."

`GET /api/topics` lists only active topics. `?include_inactive=true` returns every topic with its status
(`active`, `merged`, `retired` or `inactive`), for admin pages and search.

Search is not affected. Search still finds meetings that discuss an inactive topic.

CivicSearch themes keep their own statuses (merged or retired). The flag only touches curated topics.

## The active topics

On December 6, 2026 the owner decided to publish five topics for the first release, while the maps are audited:

- Data centers (`data-centers`)
- Flock and license plate readers (`license-plate-readers`)
- Short-term rentals (`short-term-rentals`)
- Homelessness and shelters (`homelessness-and-shelters`)
- Traffic safety (`traffic-safety`)

On December 7, 2026 the owner added a sixth (#2292):

- Access to health care (`access-to-health-care`): clinics and hospitals, dental and oral health, mental health and
  addiction treatment. It is a new curated topic (100144 in `curated_topics.csv`), matched on specific phrases such as
  "community health center", "oral health", "behavioral health" and "addiction treatment". Broad words that come up in
  other business ("treatment center" matches "water treatment center", "health insurance" matches staff benefits) are
  left out. It is descriptive only for now (`DESCRIPTIVE_TOPICS` in `llm.typesafe.propositions`): the map shows where
  it came up, with no for-or-against reading, until its own screening questions are written and a paid run is approved.

- Jobs and workforce (`jobs-and-workforce`, #2312): job training and apprenticeships, AI reskilling and upskilling,
  job fairs and career centers, the jobs a project creates (data center jobs) and chambers of commerce. Topic 100145,
  descriptive only like health care. "Jobs" and "employment" alone are left out: they match personnel items.

**Two phrases for jobs and health care (#2447).** A curated topic usually counts a meeting when one of its phrases
appears. After the first rebuild, most jobs and health care meetings rested on a single common phrase ("new jobs",
"chamber of commerce", "primary care"), usually a passing mention: 68% of jobs meetings and 65% of health care
meetings, against 4% for homelessness. On December 7, 2026 the owner decided these two topics count a meeting only
when two different phrases match. The rule lives in `dbt_project/seeds/curated_topic_link_rule.csv`; any other
curated topic can be given one the same way.

On December 15, 2026 the owner added an eighth, as one button (#3770):

- Entertainment (`entertainment`): ballparks, stadiums, arenas and sports complexes, pickleball courts, concerts and
  festivals, event venues, public art, pools, recreation centers and library money. It is topic 100146. For or against
  means for or against **spending public money**, asked as three questions: a ballpark, stadium, arena or sports complex
  (`entertainment.q-sports-venue`), pickleball courts (`entertainment.q-pickleball`), and concerts, festivals or an event
  venue (`entertainment.q-events`).

It also needs two different phrases to count a meeting. In a sample of 5,201 transcripts from 2026, words that look right
on their own were often something else, so they are left out: "ballpark" (a ballpark figure), "arena" (the public health
arena), "concert" (it also matches "concerted effort" and "in concert with"), "public library" (where many meetings are
held), and "library board" and "arts commission" (lists of appointments). With an almost identical list (it still had
"public library"), 862 of the 5,201 counted.

Entertainment has no readings yet, so its map shows where it came up, not who was for or against, until a paid read is
approved. The ranking that picks which meetings to read first (`llm.claude.side_vote_score`) is fitted on past readings,
so it leaves entertainment out until there are some.

The reason: most topic maps and stories rest on readings that are thin or not yet validated. Showing five and
auditing those first is safer than showing all of them.

## How to switch a topic on

1. Add a row to `dbt_project/seeds/topic_activation.csv` with the topic's `query_id`, `active` = `true`, the date and a
   short note.
2. Restart the API. It reads the file at start and keeps it in memory.

For a topic that already has meetings linked, no dbt rebuild is needed. A new topic such as Entertainment needs the topic
models rebuilt first, or its page is empty. If the file is missing, every curated topic counts as active and the API logs a warning, so
nothing disappears by accident.

The code is in `api/topic_registry.py`.

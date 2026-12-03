---
title: Homelessness and immigration topics
sidebar_label: Homelessness and immigration
description: The curated Homelessness and shelters and Immigration and sanctuary topics (#1132), their keywords, the keywords dropped for false hits or privacy, the meeting counts and the hand check.
---

# Homelessness and immigration topics

Issue #1132 adds two curated topics to `dbt_project/seeds/curated_topics.csv`: Homelessness and shelters (100018)
and Immigration and sanctuary (100019). They are matched like the other curated topics (see
[Crime and safety topics](./crime-and-safety-topics.md)): one keyword hit in a transcript tags the meeting, with no
LLM, and `topic_transcript_link` keeps the verbatim highlighted passage.

Meetings are distinct transcript videos whose place resolves to a state, counted on the local warehouse on
2026-11-26. States counts DC as a state.

| topic_id | Name | query_id | Meetings | States |
|---|---|---|---:|---:|
| 100018 | Homelessness and shelters | `homelessness-and-shelters` | 19,028 | 51 |
| 100019 | Immigration and sanctuary | `immigration-and-sanctuary` | 898 | 43 |

## Privacy

These are the two topics where a passage is most likely to touch a person's status, so the rules in AGENTS.md
(Privacy and data ethics) shaped the keywords:

- The topic tags the **meeting**, never a speaker. No row says that anyone is homeless, an immigrant or undocumented.
- Keywords are **policy and program phrases** (sanctuary policy, ICE detainer, immigration enforcement, homeless
  shelter, encampment, warming center), not words that describe a person's own status.
- "asylum seekers" and "undocumented immigrants" were left out: in the hand check they mostly surfaced speakers'
  personal or family stories ("my parents were asylum seekers"), which a tile would then quote. The policy phrases
  find the same debates.
- Evidence passages are verbatim caption text and carry no speaker attribution. A passage can still be a speaker
  talking about their own situation (for example "I've been living here at the navigation center"). Follow-up
  [#1135](https://github.com/getcommunityone/open-navigator/issues/1135) tracks screening such first-person passages out of served evidence.
- No minor is named by the topic data.

## Homelessness and shelters

- **Keywords:** homelessness (the stemmer also matches "homeless"), homeless shelter, homeless encampment,
  encampment, unhoused, people experiencing homelessness, camping ban, warming center, warming shelter, permanent
  supportive housing, navigation center, low barrier shelter, point in time count, tiny home village.
- **Dropped:** "supportive housing" without "permanent" ("support housing" in unrelated budget talk), "tiny homes"
  (accessory dwelling units), "emergency shelter" (disaster sheltering plans), "cooling center" (heat response).
- **Kept apart:** animal shelter phrases are only in Animal shelters (#1131).
- **Hand check:** 9 of 10 final samples on topic (shelter operations, navigation center siting, homelessness data
  work, warming centers). One hit ("this is homeless we enjoy") is a mis-caption. Because "homeless" itself is a
  keyword the topic is broad (passing mentions in police and budget reports count).

## Immigration and sanctuary

- **Keywords:** sanctuary city, sanctuary state, sanctuary policy, sanctuary jurisdiction, ICE detainer,
  immigration detainer, 287(g), immigration enforcement, Immigration and Customs Enforcement, immigrant detention,
  migrant shelter.
- **Dropped:** "sanctuary" alone (wildlife and church sanctuaries), "sanctuary county" ("Sanctuary County parks"
  matched), "welcoming city" and "welcoming community" (mostly "a welcoming city for business"), "deportation"
  (stems to "deport", which matched mis-captioned "department"), "new arrivals" (babies, puppies, COVID intake),
  "trust act" ("Safe Drinking Water Trust Act"), and "asylum seekers" and "undocumented immigrants" (privacy, above).
- **Hand check:** 9 of 10 final samples on topic (police policy on ICE cooperation, ICE detainer limits, immigration
  detention bills, school-board policy limiting enforcement in schools). The tenth was "Sanctuary County parks", so
  "sanctuary county" was dropped. "migrant shelter" matched only 4 meetings.

## Home tiles

Once a topic has linked meetings it gets a live tile on the home **Browse topics** strip (#1133, `buildTiles` in
`web_app/src/utils/homeTopicTiles.ts`), opening `/stories/<query_id>`. `LIVE_TOPIC_DECOR` gives each a blurb that
names policies and places, never a person's status, and puts them in the `community` group next to Parks funding and
Animal shelters. A separate curated topic, Homeless encampments (`homeless-encampments`, 100109), also matches
encampment phrases; it gets its own plain tile when it has meetings.

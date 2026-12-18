---
title: Parks funding, animal shelters and bike lanes topics
sidebar_label: Parks, animal shelters, bike lanes
description: The curated Parks funding, Animal shelters and Bike lanes topics (#1131), the keywords each one matches, the keywords dropped for false hits, the meeting counts and the hand check behind them.
---

# Parks funding, animal shelters and bike lanes topics

Issue #1131 adds three curated topics to `dbt_project/seeds/curated_topics.csv`: Parks funding (100016), Animal
shelters (100017) and Bike lanes (100020). They are matched the same way as the
[crime and safety topics](./crime-and-safety-topics.md): one `phraseto_tsquery` keyword hit in a transcript tags the
meeting, with no LLM, and `topic_transcript_link` keeps the verbatim highlighted passage. Homelessness and
immigration (100018, 100019, #1132) are on [their own page](./homelessness-and-immigration-topics.md).

Meetings are distinct transcript videos whose place resolves to a state, counted on the local warehouse on
2026-11-26. States counts DC as a state.

| topic_id | Name | query_id | Meetings | States |
|---|---|---|---:|---:|
| 100016 | Parks funding | `parks-funding` | 12,127 | 49 |
| 100017 | Animal shelters | `animal-shelters` | 7,483 | 49 |
| 100020 | Bike lanes | `bike-lanes` | 10,221 | 49 |

## "Park" also matches "parking"

The English stemmer folds "parking" to "park", so every phrase that contains "park" also matches the same phrase with
"parking". This is why "park" alone is never a keyword, and why several phrases from the issue were dropped after
reading their matches:

- "new park(s)": most hits were "new parking lot" and "new parking rules".
- "park funding" and "parks fund": "parking fund" (3 of 5 sampled).
- "park improvement(s)": "industrial park improvement" and parking projects.
- "park budget": parking discussions.

Phrases kept with "park" in them are ones where "parking" reads oddly (park bond, parks levy, park impact fee,
parkland dedication, park renovation, park maintenance, parks master plan). "Park bond" still picks up the
occasional "parking bonds" (1 of 5 sampled), noted as residual noise.

## Parks funding

- **Keywords:** park bond, parks bond, parks levy, park impact fee, parkland dedication, park renovation, park
  maintenance, parks master plan, parks and recreation budget, parks and recreation funding, recreation budget,
  parks capital, recreation center, splash pad, playground equipment, new playground, playground replacement, trail
  funding, Land and Water Conservation Fund (plural forms included).
- **Dropped:** "park" alone, "parking", "new park", "park funding", "parks fund", "park improvement", "park budget"
  (all match "parking", see above).
- **Hand check:** 10 of 10 final samples about park money or projects (playground replacement plans, splash pad
  timing, parks levy, parkland dedication rules); one ("by the recreation center") is a passing mention.

## Animal shelters

- **Keywords:** animal shelter, animal control, animal control officer, no kill shelter, spay and neuter, spay
  neuter, stray animals, stray dogs, stray cats, feral cats, trap neuter return, humane society, animal adoption,
  euthanasia rate, dog pound.
- **Dropped:** "shelter" alone and "shelter capacity" (homeless shelter capacity belongs to Homelessness and
  shelters), "no-kill" (the stop word "no" leaves just "kill", which matched a mis-captioned motion), "animal
  services" ("service animals ... service dogs" matched).
- **Kept apart:** no homeless or warming shelter phrase is in this topic, and no animal shelter phrase is in
  Homelessness and shelters.
- **Hand check:** 10 of 10 final samples on topic (animal control ordinances and contracts, shelter care resolutions,
  humane society funding); one mentions the Humane Society in a list of student volunteer sites.

## Bike lanes

- **Keywords:** bike lane, protected bike lane, bicycle lane, bike path, bike trail, bike route, bikeway, cycle
  track, bicycle infrastructure, bike infrastructure, complete streets, sharrows.
- **Dropped:** "bike" alone, "bike share" (scooter and bike-share programs, a different subject).
- **Hand check:** 10 of 10 final samples on topic (bike lanes in resurfacing contracts, bikeway projects, Complete
  Streets committees, sharrows in a paving bid).

## Meeting minutes and agendas

Governments that post minutes or agendas without video recordings (such as Tuscaloosa County Commission's PowerDMS
minutes) are linked through `topic_document_link` (`dbt_project/models/marts/topic_document_link.sql`, #4636). It uses
the same curated topic phrases (`int_topic_phrase`, `curated_topic_link_rule.min_phrase_hits`) against
`event_meeting_document.content`, storing one row per `(topic_id, event_meeting_document_id)` with a verbatim
`<mark>`-highlighted `evidence_passage` (screened with `screen_first_person_status` on sensitive topics, #1135).
`GET /api/topics/{topic}/meetings-by-place?include_documents=true` adds those rows beside transcript links and runs
them through `redact_response` so residents appear as "First L." and home addresses are removed.

## Home tiles

The home **Browse topics** strip builds its tiles from the topic catalog (#1133, `buildTiles` in
`web_app/src/utils/homeTopicTiles.ts`), so a topic gets a live tile that opens `/stories/<query_id>` once it has
linked meetings, and no tile before. Bike lanes uses the existing **Bike lanes** tile, which matches the `bike-lanes`
slug. Parks funding and Animal shelters get a blurb and a `community` group in `LIVE_TOPIC_DECOR`. Grouped tiles sit together, as the [crime and safety topics](./crime-and-safety-topics.md) do.

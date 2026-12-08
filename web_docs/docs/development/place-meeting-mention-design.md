---
title: Linking meetings to the places we map
description: How meeting transcripts are linked to shelters, food pantries and other mapped places, by matching our own names in the transcript, with no NER and no LLM.
---

# Linking meetings to the places we map

**Issue:** [#2317](https://github.com/getcommunityone/open-navigator/issues/2317)
**Status:** built for `homeless_resource` (2026-12-07)

## Decision

We link a meeting to a place by finding **our own name for the place** in the meeting's transcript. This is a
gazetteer match. We don't use open-ended entity recognition (NER) or a language model. The data-center models
(`data_center_meeting_mention`, `topic_company_mention`) already work this way.

**Why:** NER would tag every place name in every transcript (streets, parks, "the old Kmart"), and most of those
match nothing we map, so we'd still need a name match to link them. Name matching is free, gives the same answer
on every dbt run, and every link carries a quoted excerpt a reader can check.

Finding places we *don't* list (for example "a proposed new shelter on 5th Street") is a separate step for later.
It would need a paid model run and the owner's yes.

## Method (`place_meeting_mention`)

1. **Passages.** `stg_event_youtube_transcript__homeless` picks transcripts that say homeless, unhoused, unsheltered
   or encampment. The table's GIN index finds them in seconds; phrase queries took minutes.
   `int_homeless_transcript__passage` cuts them into ~3-minute windows and keeps those that use a help word
   (`homeless_help_regex`).
2. **Same place.** A place counts only in a meeting of its own city (`same_city`) or county (`same_county`).
3. **Distinctive name.** The name must:
   - be at least 6 characters long;
   - have two or more words;
   - keep at least 4 letters once generic words are removed ("First Baptist Church" and "Food Pantry" don't count);
   - not be the government's own name ("Hennepin County", "City of Atlanta", a state).
4. **Whole phrase, near help words.** The name matches as a whole phrase, with a help word within about 250
   characters.
5. **Evidence.** Each row keeps a `ts_headline` excerpt with `<mark>`. A row without one is dropped.
6. **Never linked:** places whose location is withheld (domestic violence shelters). A quote could reveal where they
   are.

`name_shared` marks a name that several places in the same jurisdiction share (for example two Salvation Army
sites). The meeting may mean either one, so each gets a row.

## Precision

The rules were tuned on one random sample of 50. A second, fresh sample of 50 then gave 49 right. The one doubtful
row was a park named where a meal site of the same name is listed. On the first sample, the problems were
government names ("Marion County") and one-word names ("Cameron", "Accept"). The two-word and government-name rules
removed them.

## Adding another mapped table

Add a branch to the `places` CTE of `place_meeting_mention` with:
- `place_kind`;
- the table's id, name, city jurisdiction and county jurisdiction;
- the rule that keeps withheld locations out.

If the topic's words differ from homelessness, add a passage model for that topic. Data centers already have their
own model (`data_center_meeting_mention`).

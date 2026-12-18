---
title: Place nicknames from Wikidata
description: Where a town's nickname comes from, which one shows first, as "Around [nickname]" under the town's name, how search finds a town by it, and how a person hides one.
sidebar_label: Place nicknames (Wikidata)
---

# Place nicknames from Wikidata

Issues: [#4212](https://github.com/getcommunityone/open-navigator/issues/4212), [#4425](https://github.com/getcommunityone/open-navigator/issues/4425), [#4496](https://github.com/getcommunityone/open-navigator/issues/4496).

The owner wants a town's nickname under its name on the front page and in Our Town Weekly: "Around T-Town" for
Tuscaloosa (2026-12-16). A nickname comes from a source we can link to, and never from a model. A place with no
Wikidata nickname shows no nickname line.

## The source

Two kinds of name, both from Wikidata, in English. Wikidata is CC0. Each name links to the place's Wikidata item.

- **Nicknames:** the nickname property, [P1449](https://www.wikidata.org/wiki/Property:P1449), leaving out statements
  Wikidata marks as deprecated (`name_kind` = `nickname`).
- **Also known as:** the item's English aliases (`name_kind` = `alias`), added on 17 December 2026 when the owner said
  to use them too, "just prioritize the most common" (#4496). Aliases mix nicknames with other forms of the name, so
  `stg_wikidata__place_nickname` leaves out an alias that holds the place's own name ("Tuscaloosa, Alabama"), starts
  "City of", "Town of" and the like, holds a comma or a digit, or is under 2 or over 40 characters.

`python -m ingestion.wikidata.place_nicknames` asks the Wikidata Query Service about the places that have a weekly
edition, matched to the cached Wikidata places by their Census code (the same match as
[place photos](./wikimedia-place-photos.md)). It sends up to 200 places a query, one query at a time, 5 seconds apart, as
`open-navigator`. A 429 that says how long to wait is waited out once; a second one, a 403, or a 429 with no time stops
the run. Places answered in the last 30 days aren't asked again, so the next run goes on where a stopped one left off.

Nothing is removed: `bronze_wikidata_place_nickname` keeps every nickname ever seen, and
`bronze_wikidata_place_nickname_check` records each place's last answer, and `asked_aliases` says whether that answer
included aliases. A name is current while it was in the place's last answer (`stg_wikidata__place_nickname`). Places
answered before aliases were asked (`asked_aliases` false) are asked again on the next run, whatever their age.

On 17 December 2026 the first run answered for 200 of the 1,698 places with an edition, and 5 of them had nicknames (for
example Birmingham, Alabama: "The Magic City"; Los Angeles has three, one of them "La-la-land"). The second query drew a
429 with no wait given, and so did a retry 10 minutes later, so the run stopped.

## Which nickname shows, and hiding one

At first a nickname showed only after a person approved it (#4212). On 17 December 2026 the owner decided: "use any
nick name you can find in wikidata" (#4425), and the aliases too, "just prioritize the most common" (#4496). So every
name shows, with no approval, the most used first:

- Wikidata keeps no count of how common a name is, so we count it in the place's own meetings
  (`place_nickname_mention`, gold only): for each place with two or more names, how many of its latest 100
  transcripts hold each name as a phrase, hyphens read as spaces ("T-Town" matches "T Town"). Transcripts are matched
  to the place by state and name. It takes about 2.5 seconds a place, so it isn't in the nightly build: build it with
  `place_nickname` after a Wikidata load.
- The order: a name a person picked in the `place_nickname_approval` seed, then the most mentioned, then a nickname
  before an alias, then alphabetical. The first shows. On 17 December 2026 Los Angeles's latest 100 transcripts said
  "City of Angels" in 27, "La-la-land" in 6 and "Tinseltown" in none, so "City of Angels" shows.
- Some Wikidata nicknames are jokes or insults. To take one down, add a row to the `place_nickname_hidden` seed: the
  Wikidata item, the nickname exactly as Wikidata gives it, when, by whom (a role, not an email) and why. It then never
  shows and search doesn't match it.
- After editing either seed, run `dbt seed --select <seed>`, then build `place_nickname_mention` and `place_nickname`.

## What is served

`place_nickname` (public): one row per place, `jurisdiction_id` (primary key, foreign key to `jurisdictions`),
`nickname` (the one shown), `nicknames` (all of them, most used first), `source_url` (the Wikidata item) and `approved_at`
(null unless a person picked the one shown). `GET /api/places/lookup` returns `nickname` and `nickname_source_url`, null when there is none,
and the town masthead shows "Around [nickname]" under the name. Our Town Weekly's web pages sit under that masthead, so
they show it too. The weekly email doesn't yet: [#4399](https://github.com/getcommunityone/open-navigator/issues/4399).

Place search (`/api/search?types=jurisdictions`) also matches a place's nicknames: "Magic City" finds Birmingham, and
the result says "Also called The Magic City" (`metadata.nickname`). Search reads nicknames only where `place_nickname`
is served; elsewhere it matches names only, so a database that hasn't published the table still answers.

---
title: Place nicknames from Wikidata
description: Where a town's nickname comes from, how a person approves it, and how it shows as "Around [nickname]" under the town's name.
sidebar_label: Place nicknames (Wikidata)
---

# Place nicknames from Wikidata

Issue: [#4212](https://github.com/getcommunityone/open-navigator/issues/4212).

The owner wants a town's nickname under its name on the front page and in Our Town Weekly: "Around T-Town" for
Tuscaloosa (2026-12-16). A nickname comes from a source we can link to, and never from a model. A place with no
approved nickname shows no nickname line.

## The source

Wikidata's nickname property, [P1449](https://www.wikidata.org/wiki/Property:P1449), in English, leaving out statements
Wikidata marks as deprecated. Wikidata is CC0. Each nickname links to the place's Wikidata item.

`python -m ingestion.wikidata.place_nicknames` asks the Wikidata Query Service about the places that have a weekly
edition, matched to the cached Wikidata places by their Census code (the same match as
[place photos](./wikimedia-place-photos.md)). It sends up to 200 places a query, one query at a time, 5 seconds apart, as
`open-navigator`. A 429 that says how long to wait is waited out once; a second one, a 403, or a 429 with no time stops
the run. Places answered in the last 30 days aren't asked again, so the next run goes on where a stopped one left off.

Nothing is removed: `bronze_wikidata_place_nickname` keeps every nickname ever seen, and
`bronze_wikidata_place_nickname_check` records each place's last answer. A nickname is current while it was in the
place's last answer (`stg_wikidata__place_nickname`).

On 17 December 2026 the first run answered for 200 of the 1,698 places with an edition, and 5 of them had nicknames (for
example Birmingham, Alabama: "The Magic City"; Los Angeles has three, one of them "La-la-land"). The second query drew a
429 with no wait given, and so did a retry 10 minutes later, so the run stopped.

## Approval

A place can have several nicknames, and some are jokes or insults, so none shows until a person approves it. The
`place_nickname_approval` seed holds each approval: the Wikidata item, the nickname exactly as Wikidata gives it, when,
by whom (a role, not an email) and an optional note. Add a row in a pull request and run
`dbt seed --select place_nickname_approval`, then build `place_nickname`. To take a nickname down, remove its row.

## What is served

`place_nickname` (public): one row per place, `jurisdiction_id` (primary key, foreign key to `jurisdictions`),
`nickname`, `source_url` (the Wikidata item) and `approved_at`. When two nicknames are approved for one place, the
earliest approval wins. `GET /api/places/lookup` returns `nickname` and `nickname_source_url`, null when there is none,
and the town masthead shows "Around [nickname]" under the name. Our Town Weekly's web pages sit under that masthead, so
they show it too. The weekly email doesn't yet: [#4399](https://github.com/getcommunityone/open-navigator/issues/4399).

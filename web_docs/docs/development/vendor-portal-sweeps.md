---
sidebar_position: 47
title: Vendor portal sweeps
description: How we find a government's meeting-software portal on the vendor's own host, vendor by vendor, and how a match is confirmed.
---

# Vendor portal sweeps

Issue #4448. We mostly find a government's meeting portal from a link on its own website, so a place whose site
doesn't link it, or that has no site on record, stays without agendas and minutes. A sweep works the other way round:
it guesses each city, town and county's portal address on the vendor's own host and keeps a guess only when the
vendor confirms the portal exists and the address was built from that place's own name and state.

Municode Meetings has its own sweep (`scrapers.discovery.municode_sweep`, #4433; see
[Meeting platform readers](./meeting-platform-readers.md)). Every other vendor goes through one command:

```bash
python -m scrapers.discovery.vendor_sweep --vendor civicclerk --limit 50 --dry-run   # time a sample, write nothing
python -m scrapers.discovery.vendor_sweep --vendor civicclerk --states AL,GA
python -m scrapers.discovery.vendor_sweep --vendor civicclerk                        # every place, resumable
python -m scrapers.discovery.vendor_sweep --vendor civicclerk --needs-agendas        # only places with recordings and no agendas
```

## Vendors

| Vendor | Address we guess | How a match is confirmed |
|---|---|---|
| eScribe | `pub-<tenant>.escribemeetings.com`; the tenant is often the bare name (`pub-orinda`), sometimes with the state (`pub-marvinnc`, `pub-alamance-nc`) or "city of" (`pub-cityofbaraboo`); counties also `pub-<name>county` | A made-up name has no DNS record, so most guesses cost one DNS lookup and no web request. A name that resolves is read once (its robots.txt first), and its page must name the government and its state ("City of Orinda", "Orinda, CA"), because a bare name is shared by places in many states |
| CivicClerk | `<tenant>.portal.civicclerk.com`; the tenant is the name and state: `abbevillela` for a city or town, `adamscowa` or `adamscountywa` for a county (`<name>parishla` too in Louisiana) | The tenant's API, `<tenant>.api.civicclerk.com/v1/Events`, answers with a list of events; it answers 404 for a tenant that doesn't exist. The portal page itself is the same for every name, so it can't confirm anything |
| Legistar | `<tenant>.legistar.com/`; counties try `<name>county`, `<name>`, `<name><st>`, `<name>county<st>`, `countyof<name>`; municipalities try `<name>`, `<name><st>`, `<name>-<st>`, `cityof<name>` / `townof<name>` | We do not sweep `webapi.legistar.com` (HTTP 403 Akamai "Access Denied" for unknown tenants). A made-up portal name returns HTTP 200 with `"Invalid parameters!"` instead of a 404 or DNS miss, so each guess is read once on the portal host and its page text (title and body, without scripts or styles) must name the government and its state |
| CivicPlus Agenda Center | `https://<website_host>/AgendaCenter`, using each government's own `website_url` on record (social/non-gov hosts skipped) | Checks that host's `robots.txt` first; keeps HTTP 200 pages that carry real CivicPlus AgendaCenter markup (`/AgendaCenter/ViewFile/(Agenda|Minutes)/_MMDDYYYY-ID`, `catAgendaRow`, `cp-Agenda`, or `cat-listing` + `CivicPlus`), rejecting 404s, redirects, and soft-404 pages. A site that forwards the same page to its `www.` twin is followed once (one in four of these sites does). A .gov, .mil or government .us site's own Disallow doesn't stop the read (#2736); a Crawl-delay is waited, and one over 60 seconds leaves the site out |

Still to come: BoardDocs. Dropped: NovusAGENDA (wildcard DNS `69.5.90.24` dropping TLS, #3237). Owner decisions
(2026-12-19, #4448; checked 2026-12-18):

- **IQM2** (full sweep skipped): asks for 60 seconds between requests in its robots.txt (`Crawl-delay: 60`). A full sweep
  of about 70,000 guesses would take about 49 days, violating the 3-day rule; any future run must use a short capped
  list (≤ 4,320 requests = 3 days max).
- **Granicus and PrimeGov** (allowed): polite subdomain/tenant sweeps to discover public government portals are allowed
  even where `robots.txt` disallows every agent, identifying as `open-navigator`, one request at a time, stopping on
  403/429/bot check, and never logging in.

The CivicClerk pattern comes from the 723 portals we had found by link on 2026-12-18: 534 cities and towns are
`<name><st>`, and 136 counties `<name>co<st>` or `<name>county<st>`. Two of the county-style names belong to the
county's school board (`hanovercova` is Hanover County Public Schools).

## Judging a guess

- **Exact guess** (the place's whole name and state): the place's, unless another government in the state has the same
  name. Then the one with a population on record owns it, as in #4433; otherwise it goes to the report for a person.
- **Shortened guess** ("Agawam Town" becomes `agawamma`): also needs the portal's own events to name the government
  ("Town of Agawam"), and no other government in the state may have the short name.
- **A school board's portal**: when the events read as a school board's and don't name the government, the guess goes
  to the report, never to the place.
- **eScribe and Legistar**: the page must name the government ("City of Orinda", "Gloucester County", "Seattle City
  Council"; a school system's name such as "Gloucester County Public Schools" doesn't count) and its state ("Orinda,
  CA", "Washington"), and the address may carry no other state. Shared names in the state follow the population rule
  above. Middlesex County, New Jersey is rejected for `pub-middlesexcounty`, which is Middlesex County, Ontario's.
  For Legistar, a 404, redirect, or `"Invalid parameters!"` stub body counts as a miss.

- **A large city or county whose page doesn't say its state**: the page is taken as its own when it has at least 50,000 people
  and ten times as many as any other place of that name (Seattle, Detroit), unless the page names another state or province.
- **PrimeGov's page often names nobody.** Then the address decides: the place's name and state, or a large place's name as in
  the rule before. A page that names any other city, county, board, school or district is turned down, and an address that fits
  both a city and its county (`sandiego`) goes to the report.

## Only where agendas are missing

`--needs-agendas` keeps the places with a recording this year and no agenda or minutes on file, those with the most recordings
first (#4448, 2026-12-30). That cut CivicClerk from 35,389 places to 1,314. `--recheck-rejected` asks again only about the
places an earlier run turned down, after a rule changes.

## Rules

The sweep follows AGENTS.md "Scraping" and "Public meeting platforms":

- It identifies as `open-navigator` and sends one request at a time to the vendor, 2 seconds apart by default
  (`--gap`), because every tenant is one service. DNS lookups go to our own resolver, 0.05 seconds apart. A name is
  looked up fully qualified (with a trailing dot): otherwise the resolver also tries it under the local search domain,
  and a missing name took 10 to 23 seconds instead of 0.01. When our resolver gives up on a name, a public one (Cloudflare) is asked
  over HTTPS.
- CivicClerk's robots.txt is one file for every tenant (checked 2026-12-18: the same file for a real and a made-up
  tenant), so it is read once at the start; if it disallows us, nothing else is sent. Legistar's robots.txt returned
  404 (checked 2026-12-18 on `seattle.legistar.com/robots.txt`: no restrictions, no `Crawl-delay`) and is also checked
  once at the start so the sweep stops if Legistar later adds a disallow rule. eScribe's is read for each host
  that resolves, and a host that disallows us is skipped. CivicClerk's allows every agent
  except named AI crawlers, and says `ai-train=no`: we never train a model on it.
- No login and no bot check. A 403, 429 or bot check stops the sweep, and so do 10 places in a row with no answer. CivicPlus is
  read on each town's own site, so one town's refusal ends only that town, and 10 refusals among the last 20 sites end the sweep.
  A town's site that refuses the VPN (a 403 or a bot check) is tried once from the home line (#2555), and counts as a refusal
  only when that fails too. A 429 is never retried.

## What it writes

A found portal goes to `bronze.bronze_jurisdiction_meeting_source` with `found_on = '<vendor>_sweep'` (for example
`civicclerk_sweep`), so `python -m scrapers.platforms.run --known-sources --platform civicclerk` reads its meetings.
Every place settled in a run that writes goes to `data/cache/vendor_sweep/<vendor>/checked.jsonl`, and a re-run skips
it (`--recheck` to try again). Each run writes a report beside it with every found and ambiguous portal.

The meeting-source survey keeps every `*_sweep` row when it surveys a place again (`municode_sweep`,
`civicclerk_sweep`, `escribe_sweep`, `legistar_sweep`), because it can't confirm those portals from their pages (#4448, 2026-12-18).

## Size (AGENTS.md, Big jobs)

Measured on 2026-12-18 with `--limit 50 --dry-run`: 50 places and 91 requests in 3 minutes 15 seconds, about 2.1
seconds a request, and 4 county portals found (Oakland and Macomb, Michigan; Pierce, Washington; Montgomery,
Pennsylvania).

eScribe, measured the same day: 50 places and 232 DNS lookups in 13 seconds, one portal read (rejected, see above).
A full run is 35,387 places and 111,217 lookups, about 2 hours, plus one robots.txt and one page for each name that
resolves, 2 seconds apart.

A full CivicClerk run checks 35,389 places with 38,506 requests: about 23 hours, free, a few megabytes of reports.
With `--include-other-vendors` it is 38,149 places and about 25 hours. The order is best first: places with no
meeting vendor, counties and cities by population, then towns.

With `--needs-agendas`, measured on 2026-12-30 in places an hour: eScribe 13,203, CivicClerk about 1,250,
CivicPlus 718, Legistar 440, Granicus 74 (10 seconds between requests, about 17 hours in all).

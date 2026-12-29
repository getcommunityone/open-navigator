---
title: Help agent tools (MCP)
description: Design for the MCP tools that help a person get care, shelter, food, jobs, local services and a say in local issues, from real sources only.
---

# Help agent tools (MCP)

**Issue:** [#2294](https://github.com/getcommunityone/open-navigator/issues/2294)
**Status:** approved by the owner (2026-12-07). `find_help`, `local_issue` and `get_service` built (#2294, build order steps 1 to 3).
**Builds on:** the MCP server ([#2281](https://github.com/getcommunityone/open-navigator/issues/2281), `packages/mcp-server`), rate limits ([#2280](https://github.com/getcommunityone/open-navigator/issues/2280))

## Problem

Today our MCP server answers research questions about meetings, bills, nonprofits and governments. It doesn't help
a person do anything. When someone asks an assistant "where can I sleep tonight in Tuscaloosa?" or "how do I
register my boat?", the server should get them to real help where they live, and say where each answer came from.

## The agent loop

Each tool does one step. The assistant chains them.

1. **Place.** Resolve where the person is. The person gives a city, county, ZIP or a point. The existing resolver in
   `navigator_mcp/places.py` (`find_governments_by_name`, `find_governments_by_zip`, `find_local_governments`)
   returns a `jurisdiction_id`.
2. **Need.** Pick one need from a fixed list (below). The assistant maps the person's words to it; the server never
   guesses a need from free text.
3. **Resources.** Call one tool for that need. It returns real rows, each with its source, link and date, or an
   explicit "not available".
4. **Next step.** Each result says what to do next: call this number, open this official form, come to this meeting.
   The server links to the official place to act. It never acts for the person.

## Tools

Each tool has a `version` that changes whenever its inputs or outputs change, and tests against known answers
(AGENTS.md, "Context for models and agents").

### `find_help(place, need, near=None)`

Real places that help, near the person.

| Input | Type | Notes |
|---|---|---|
| `place` | string | A `jurisdiction_id`, GEOID, place name or ZIP; resolved as in step 1 |
| `need` | enum | `shelter`, `food`, `health_care`, `dental`, `mental_health`, `addiction`, `women`, `pets_allowed`, `jobs` |
| `near` | `{lat, lon}` or null | Optional. Used for this one call to sort by distance. Never stored or logged. |

Output: `{available, items[], note, version}`. Each item carries `name`, `kind`, `url`, `phone` (official only),
`address` (organizations only; null when the location is withheld), `source`, `source_url`, `as_of` and
`distance_miles` (nullable). Since version 1.1.0 (#2319) each item also carries `faith_based` (true, or null when
unknown; never false), `faith_affiliation` (the named network, e.g. Catholic Charities) and `faith_label`, the neutral
text shown next to the name ("Faith-based (Catholic Charities)"). Items are never ordered or filtered by it.

| Need | Source behind it | Status |
|---|---|---|
| `shelter`, `food`, `women`, `pets_allowed` | `public.homeless_resource` through `GET /api/homeless-resources` (HomelessShelterDirectory, Feed America, government open-data layers) | **Built** (#2285, #2309, #2310, #2289) |
| `health_care` | The same table, tag `health_care` (HRSA health center sites) | **Built** |
| `dental` | HRSA sites that offer dental services. The site file doesn't say which do; it needs HRSA's service-level data. | Follow-up |
| `mental_health`, `addiction` | SAMHSA FindTreatment.gov locator (public federal data). Always also returns the 988 Suicide & Crisis Lifeline (call or text 988). | Follow-up |
| `jobs` | `public.job_resource` (American Job Centers) | `GET /api/jobs?jurisdiction_id=&state=` (#2356); not `job_claim`, which is what speakers said a data center would bring |

On top of any listings, `shelter` always adds 211 and, since version 1.2.0 (#5239), `local_contact`: the referral contact of
the place's [Continuum of Care](../data-sources/continuums-of-care.md), from
`GET /api/homeless-resources/continuum-of-care`. HUD's list is from 2021, so `what` says the year and that it may have
changed. It is null when HUD's map puts the place in none, or lists no contact. A need with no source returns `available: false` and the note "Not available here yet. Call
211 or visit 211.org." It never returns an invented listing.

### `local_issue(place, topic)`

What the person's local government is doing about something they worry about (crime, traffic safety, surveillance
cameras, data centers, housing), and how to have a say.

| Input | Type | Notes |
|---|---|---|
| `place` | string | As above |
| `topic` | enum | An **active** curated topic slug from `api/topic_registry.py` (`topic_activation.csv`) |

Output sections, each with links and dates:

- **What was said and decided:** the topic's meetings and decisions here (`topic_transcript_link`,
  `event_decision`), plus places named in those meetings (`place_meeting_mention`, #2317).
- **Next meeting:** `topic_upcoming`, with date, body and agenda link.
- **How to comment:** the body's public comment instructions, from the agenda or the body's page.
- **Who works on it:** local groups (`/api/topic-local-groups`, for example DeFlock groups for cameras).
- **Who decides:** officials at their official contact only (`contact_official`).

As built (step 2): the sections are read from `/api/topics/{slug}/status`, `/api/topics/{id}/meetings`,
`/api/topics/{id}/decisions` (on-topic only), `/api/topics/{slug}/upcoming`, `/api/topics/{slug}/local-groups` and
`/api/officials/contacts`. Places named in meetings (`place_meeting_mention`) are not served yet: serving them needs
the "First L." rule on quoted passages and a per-place cap first. How to comment is a pointer to the next agenda until
comment instructions are extracted.

### `get_service(place, service)`

The official portal and steps for a common local service.

| Input | Type | Notes |
|---|---|---|
| `place` | string | As above |
| `service` | enum | `311`, `boat_registration` and, since #5588, `local_code`, `permits`, `business_license`, `trash`, `short_term_rental`, `property_tax`; the owner approves the list |

Output: `{available, portal_url, steps[], documents[], fees, source_url, checked_date, version}`. The data comes from
a curated, source-cited table (below). The server never files, pays or submits anything. "File a 311 request for
me" would need its own issue and the owner's yes.

## Data contracts

### `public_service_link` (new seed, then a mart)

- **Grain:** one row per (jurisdiction, service).
- **Primary key:** `public_service_link_id` = md5(`jurisdiction_id`|`service`).
- **Foreign key:** `jurisdiction_id` → `jurisdictions`.
- **Columns:**
  - `service` (text)
  - `portal_url` (text, official domain only)
  - `steps` (text[])
  - `documents` (text[])
  - `fees_text` (text, quoted from the source)
  - `source_url` (text)
  - `checked_date` (date)
  - `state_code`, `state`
- **State-level services.** Boat registration belongs to the state, so it carries the state's row for every
  jurisdiction in that state, rather than one row per city.
- **Upkeep.** Rows are added by hand from the official site, with the date checked. A row older than a year shows
  its date and "check the official site".

### Already built

- `public_service_link` and `GET /api/public-services` (#2357). Coverage and sources are in
  [Public service links](../data-sources/public-services.md).

- `homeless_resource` (one row per resource site per source) and `GET /api/homeless-resources`. The contract is in
  [Homeless resources](../data-sources/homeless-resources.md).
- `place_meeting_mention` (one row per place, meeting and passage; #2317).

## Wait times and availability (#2897)

People who need care ask "how long will I wait?" and "is anything open today?". **Phase 1 gives links, not live
numbers:** for each ER, urgent care and clinic we list, it shows where to check.

**The rules**

- **The emergency notice comes first.** Every view that mentions a wait starts with: "In an emergency, call 911 or go
  to the nearest emergency room. Don't wait on a website." It also says this isn't medical advice.
- **Only links the facility or its health system publishes:**
  - its posted ER or urgent-care wait page;
  - its online check-in or "On My Way" page;
  - its public "find care / schedule" page;
  - its patient portal's *public* page;
  - its official phone, labelled "Call to ask if they're running behind".
- **Each link is checked by hand** against the facility's own site and carries the date it was checked. A link
  checked more than 180 days ago, or a dead one, is dropped, not shown.
- **A facility with no web link but an official phone gets the phone fallback.** That is "Call … and ask if they're
  running behind", not an empty promise. A facility with neither isn't listed.
- **Third-party estimates are "other estimates", never scraped.** That covers erwaittimes.org, WhoWaits and Zealthy.
  They are listed only when their terms are recorded as allowing a link (AGENTS.md, Scraping).
- **Never:**
  - log in to a patient portal;
  - store anything about a reader's health;
  - tie a care search to a person.

  The route logs and traces only the place and the kind asked about.
- **Pilot:** Tuscaloosa County (DCH Health System and nearby urgent care).

**Data**

`facility_care_link` is a hand-checked seed, then a model:

- **Grain:** one row per facility and `link_kind`.
- **Primary key:** `facility_care_link_id`, a hash of the facility and the kind.
- **Foreign keys:** `jurisdiction_id` → `jurisdictions`; `ccn` → `hospital` once that mart exists (#2623).
- **Columns:** `facility_name`, `link_kind` (`er_wait`, `urgent_wait`, `online_check_in`, `find_care_schedule`,
  `patient_portal_public` or `phone`), `url_or_phone`, `publisher` (`facility`, `health_system` or `third_party`),
  `checked_on` and `notes`.
- **Excluded from serving:** stale rows, and third-party rows without recorded permission.

**API (built, first part of #2897, 16 Dec 2026)**

`GET /api/help/care-links?jurisdiction_id=&kind=er|urgent|clinic` returns `available`, `emergency_notice`,
`not_medical_advice`, `facilities` (each with `facility_name`, `ccn`, `links` and `fallback`) and `note`.

- Each link has `link_kind`, a plain `label`, `url_or_phone`, `publisher` and `checked_on`.
- **Link order by kind:**
  - `er`: the ER wait, then check-in, then phone;
  - `urgent`: the urgent-care wait, then check-in, then phone;
  - `clinic`: find care / schedule, then the portal's public page, then check-in, then phone;
  - no kind: every kind of link, wait pages first and phone last.
- The route applies the 180-day rule again, so a stale row is never served.
- Until the table is published, it answers 200 with `available: false`, the notice and no facilities. Any other
  database failure answers the same way, with the error logged, so the notice is never missing.
- The response adds `label`, `fallback`, `available`, `not_medical_advice` and `note` to the issue's contract.

**Help agent (built, second part of #2897, 16 Dec 2026)**

`get_service(place, service)` takes `emergency_room`, `urgent_care` or `doctor` as well as the public services. It calls
`/api/help/care-links` with `kind` `er`, `urgent` or `clinic` and returns the same `emergency_notice`,
`not_medical_advice`, `facilities` and `links`. The notice is first in its notes, and it is returned even when no link
is loaded or the API fails.

**Place page (built, third part of #2897, 16 Dec 2026)**

On the place page's "Get help here" section, the **Health care** tab (`?help=health_care`) shows "Check a wait or book a
visit", followed by the place name, above the listings (`web_app/src/components/place/CareLinks.tsx`). It calls
`/api/help/care-links?jurisdiction_id=` with no kind, so every kind of link shows, wait pages first and phone last.

- The 911 notice is the first line, whatever happens: while loading, when the request fails, when the table isn't
  published and when the place has no links. The "isn't medical advice" line follows.
- Each facility lists its links with their plain labels and the date each was checked. A web link opens only when it is
  `http(s)`; a phone becomes a `tel:` link. A third-party link reads "(other estimates)".
- A facility with only a phone shows the API's phone fallback.
- No links, or no table yet, says so in plain words and tells the reader to call. Nothing is made up.
- Only the place is sent. Nothing about the reader is asked for or kept.

**Model (built, fourth part of #2897, 16 Dec 2026)**

- **Seed:** `dbt_project/seeds/facility_care_link_seed.csv` holds the issue's columns plus
  `third_party_terms_allow_link`, a boolean that is true only when a person has read a third party's terms and they
  allow linking. It holds only its header until a person checks the first links. A row is added only after its link was
  opened on the publisher's own site on `checked_on`.
- **Model:** `facility_care_link`. One row per facility and kind. A facility is its `ccn`, or else its name in its
  jurisdiction. It adds `state_code` and `state` from `jurisdictions`. It keeps only:
  - links checked in the last 180 days;
  - `https://` pages, or a phone;
  - third-party links with `third_party_terms_allow_link` true;
  - rows whose `jurisdiction_id` is in `jurisdictions`, so the foreign key holds.
- **Published:** to `public` with the launch-scope state filter.
- **Tests:**
  - in dbt: the unique primary key, `relationships` to `jurisdictions`, the accepted `link_kind` and `publisher`
    values, `url_or_phone` not null, `assert_facility_care_link_fresh_and_allowed` and
    `assert_facility_care_link_one_per_facility_kind`;
  - on real Postgres: `tests/db/test_facility_care_link_model_2897.py`.
- **Decision (cloud worker 2, 2026-12-16):** `ccn` has no foreign key yet. There is no `hospital` mart (#2623), so
  `ccn` will reference it once it exists, as `hospital_ed_time`'s `ccn` does. Third-party permission is its own column,
  not a word in `notes`, so the rule can be tested.

**Still to come on #2897**

- A person checks the Tuscaloosa County links (DCH Health System and nearby urgent care) by hand on each facility's
  own site, and adds them to the seed.

**Phase 2 (a separate issue):** a live wait number, shown only where the facility publishes it publicly and its terms
allow reuse. It shows "as of" with the time, and is hidden once it is older than 30 minutes.

## Privacy

These follow AGENTS.md, "Privacy and data ethics" and "Our users' data".

- **What a person tells us.** A person's place, coordinates, need and words are used for the one call. They are not
  stored, logged or put on a trace with an identity. Spans record the tool name, the need and the result count only.
- **Domestic violence shelters** never come back with an address or coordinates, and are never sorted by distance.
  They come back by area, with their phone number.
- **Contact details.** Officials appear only at their official address. Staff names from source directories stay in
  bronze and aren't served.
- **No action for the person.** No tool contacts anyone, files a form or pays for anything.
- **A health need** names a kind of help, never a diagnosis. The server doesn't remember it.

## Simple first

- One need per call, one list per answer.
- Each answer leads with the nearest or most relevant few (five by default), then "more at this link".
- 211 and 988 are always offered when the listing is thin, not buried.

## Build order

1. `find_help` over what is built (shelter, food, women, pets, health care), with known-answer tests (Tuscaloosa
   radius, Montgomery county, a state with no listings).
2. `local_issue` over existing marts and routes.
3. `public_service_link` seed for `311` and `boat_registration` in the launch states (AL, GA, MA, WA), after the
   owner approves the service list. Then `get_service`.
4. The follow-up sources, each through its own issue:
   - SAMHSA treatment locator (#2354)
   - HUD CoC contacts (#2355)
   - a job API route (#2356)
   - `public_service_link` (#2357)
   - 211 feeds (#2311)
   - HRSA dental flag (to open when HRSA's service-level data is found)

## Decisions

- **Name matching, not open-ended NER.** Linking meetings to the places we map uses our own names (#2317). Finding
  places we don't list would need a paid model run and the owner's yes.
- **Links, not filing.** The server points to the official form and does not submit it, so it never acts in a
  person's name.

---
title: Governing bodies, members and roles
description: How a place page shows who governs it, which body held each meeting, who sits on each body in what role, and which officials were heard most recently, from meeting titles, platform body fields, rosters and roster-matched speaker turns.
---

# Governing bodies, members and roles

Issues: parent [#1441](https://github.com/getcommunityone/open-navigator/issues/1441); bodies
[#1442](https://github.com/getcommunityone/open-navigator/issues/1442), members
[#1443](https://github.com/getcommunityone/open-navigator/issues/1443), officials heard
[#1444](https://github.com/getcommunityone/open-navigator/issues/1444), API
[#1445](https://github.com/getcommunityone/open-navigator/issues/1445), UI
[#1446](https://github.com/getcommunityone/open-navigator/issues/1446). Decided 2026-11-28.

## The problem

The owner asked for "a feature for organizing the council or committee for all cities, and what person or role each
person is". A place page should say which bodies govern the place (city council, planning and zoning, board of
adjustment, committees), how many of their meetings we hold, who sits on each and in what role, and which officials
were heard most recently with a link to the moment. A peer product shows this; it is listed in citations as
reference only, and nothing of theirs is fetched, copied or reused.

## Bodies come from what the meetings say

A meeting's title or body field names the body that met, in many spellings: "Tuscaloosa Zoning Board of
Adjustments", "Zoning Board of Adjustment Meeting - Oct 26, 2026", "BOC Business Session". `int_meeting_body__matched`
reads three meeting sources:

| Source | Text tried, in order |
|---|---|
| YouTube videos with a jurisdiction (`event_youtube_with_jurisdiction`, minus videos the meeting-kind screen says are not public meetings) | the title, then the AI body name on `event_meeting` |
| Legistar / Granicus (`platform_meeting`) | the platform's body name, then the title |
| Scraped agendas and minutes (`event_meeting_document`) | the body name, then the meeting title |

Each text is cleaned (`clean_meeting_title_for_body`: dates, times, brackets, the place's own name, a state name or
code after it, and filler such as "meeting", "regular", "livestream" go) and then tried against the ordered pattern
seed `seeds/governing_body_pattern.csv`. The first pattern whose `applies_to` (any, municipal, county,
school_district) fits the place wins:

- curated bodies: school board, planning and zoning, zoning board of adjustment or appeals, planning commission or
  board, zoning commission, historic preservation, board of health, and the place's own governing body (city/town/
  village/common/borough council, aldermen, select board, village board, county commission, board of supervisors,
  commissioners court, fiscal court, county council);
- council sessions ("Pre-Council Briefing", "Council Work Session", "Committee of the Whole") count as meetings of the
  governing body but do not vote on its name;
- `__skip__`: a county body named in a city's video ("Tuscaloosa County Commission" stamped on the city) is not
  the city's, so the meeting gets no body rather than a wrong one;
- generic rules build a key from the cleaned name for anything ending in committee, commission, authority, board,
  council, task force, district or agency ("Finance Committee" becomes `committee:finance_committee`).

A title that names no body (a ceremony, a news clip, "Community Development Meeting") stays unlinked. On the
2026-11-28 warehouse, 72% of 229k meetings matched a body.

### Why a seed and a Python twin

Transformations live in dbt (CLAUDE.md), so the warehouse resolves titles in SQL. The same regexes live in
`ingestion.governance.body_titles` so pytest can pin the behaviour on real titles in CI, where there is no warehouse.
Both read the one pattern seed, and both are checked against the one example seed
(`seeds/governing_body_title_example.csv`): pytest for Python, `tests/assert_governing_body_title_examples.sql` for
SQL. Patterns use only syntax both engines read the same way (no `\b`; word edges are `(^| )` and `( |$)` over the
single-spaced cleaned text), and an alternative that is a prefix of another comes after it, because Postgres prefers
the longest alternative and Python the first. A parity run over 41k real titles found no differences in the cleaned
text.

## governing_body and meeting_body

- `governing_body`: one row per jurisdiction × body. PK `governing_body_id` = md5(jurisdiction_id | body_key); FK
  `jurisdiction_id`. `body_name` is the name most of its meetings use (else a default for its type); `meeting_count`
  counts distinct meeting dates on file, so a re-upload or the same meeting from two sources counts once (a council
  meeting and its pre-council briefing on the same day count as one date). A place whose officials include a mayor or
  council members gets its governing body even with no meetings (`sources` includes `roster`, `meeting_count` 0).
- `meeting_body`: one row per matched meeting, with FKs to `governing_body`, `jurisdictions`, `platform_meeting` and
  `event_meeting`, the title, date, recording URL and which text and pattern matched.

Since [#2536](https://github.com/getcommunityone/open-navigator/issues/2536), every government has one main body here, seen
or not. `name_source` says whether its name was `observed`, came from a `source` or is a `default`, and `sources` is empty
when no record names it. See [Governing body names](../data-sources/governing-body-names.md).

## Kinds of body (body_group, body_subtype)

`governing_body` sorts each body into the owner's kinds of local body (#3092, 2026-12-10). The seed
`seeds/body_type_group.csv` (PK `body_type`) gives every `body_type` a `body_group` and a default `body_subtype`. Name
rules in `governing_body.sql` then refine it. The first rule that matches wins:

| body_group | What it holds | body_subtype values |
|---|---|---|
| `governing` | City or town council, board of county commissioners or supervisors, select board or aldermen, town meeting | `council`, `county_commission`, `select_board`, `town_meeting`, `representative_town_meeting` |
| `committee` | Standing or special committees, and advisory committees | `standing`, `advisory`, `committee_of_the_whole` |
| `board_commission` | Planning commissions, zoning boards and boards of adjustment, regulatory and oversight bodies | `planning`, `planning_zoning`, `zoning_adjustment`, `historic_preservation`, `commission`, `board`, `advisory`, `oversight` |
| `special_district` | School boards, authorities and district boards | `school_board`, `authority`, `water_sewer`, `fire`, `transit`, `parks`, `industrial_development` |
| `state` | A state legislative chamber, outside the local groups | `legislature_chamber` |
| `unknown` | A `body_type` the seed doesn't list (add it to the seed) | null |

The name rules, matched case-insensitively on `body_name` at word edges:

1. **Town meeting first** (the owner's top priority): "Representative Town Meeting", then "Town Meeting", on any type but
   a committee or a state chamber, and not when the name also says committee, association or study ("Town Meeting
   Study Committee" stays a committee). "Town Council Meeting" doesn't match.
2. **Governing names on a board, commission or committee:** selectmen, selectwomen, select board, selectboard,
   alderman or aldermen go to `select_board`. Board of (county) commissioners or supervisors, county board or
   commission (of) commissioners or supervisors, county commissioners, fiscal court, commissioners court, quorum court
   or police jury go to `county_commission`. "County Board of Health" stays a board.
3. **Advisory:** "advisory" or "task force" on a committee (group `committee`), board or commission (group
   `board_commission`), before the special-district words, so "Water Quality Advisory Board" is advisory.
4. **Special districts among boards and authorities:** water, sewer, wastewater, sanitation, utilities or stormwater go to
   `water_sewer`. Fire or emergency services go to `fire`. Transit, transportation authority, airport or port authority
   go to `transit`. Park or parks (and recreation) district goes to `parks`. Industrial development, or an economic
   development authority or corporation (a commission too), goes to `industrial_development`. A council's "Water
   Committee" stays a committee.
5. "Committee of the whole" goes to `committee_of_the_whole`.
6. **Oversight boards and commissions:** ethics, civil service, police review or oversight, civilian review,
   conservation or library go to `oversight`.

Counts by group, from the `body_type` counts of 2026-12-10, before the name rules move any body: governing 1,590
(council 1,411, county commission 179), committee 2,406, board_commission 3,899 (board 2,729, commission 359, planning
commission 351, board of adjustment 220, planning and zoning 160, historic preservation 80), special_district 1,392
(school board 1,214, authority 178), state 100. The name rules move some boards and committees into governing and
special_district. The counts after them come from the next rebuild:
`select body_group, body_subtype, count(*) from public.governing_body group by 1, 2 order by 1, 3 desc`.

## Members and roles (body_membership)

`body_membership` has one row per body × member × role (a council member who is also president pro tem has two
rows). Sources, in order of trust; when two give the same member the same role on the same body, the first wins:

| Source | What it gives | How it is tied to a body |
|---|---|---|
| Officials data (`person_government` + `person_government_term`) | mayors and council members, district, start/end dates from terms (a seed term beats a roster snapshot; a term with no end beats an ended one) | the place's own governing body |
| Council roster scraper (`scrapers.municipal.council_roster`, rows `ocd-membership/scraped-...`) | council members a city's own site lists | the place's own governing body; `source = council_roster` |
| Legistar office records (`scrapers.platforms.legistar_people`) | current seats on every Legistar body (council, committees, boards) with title and dates | the body name is resolved with the same title rules as meetings; the member is tied to a `person_government` row only on an exact name key in the same place |
| OpenStates chamber memberships (`stg_openstates__chamber_member`) | state senators and representatives with district | two chamber bodies at the state jurisdiction (`legislature_upper`, `legislature_lower`), FK to `legislator` |

Officials data also lists staff, judges and members of other boards, so only a title that holds a seat on the governing
body counts there (`holds_governing_seat`, #5152): mayor, council member, alderman, select board, city or town
commissioner, village or town trustee, village president, town supervisor. "Library Trustee", "Planning Commissioner" and
"City Secretary" don't. A title we can't place ("Trustee") is left out, and so is one that joins a seat and a staff post
("Mayor/Fire Chief"). On December 23, 2026 that was about 16,900 linked officials with a seat and 23,700 without.

Roles come from the title through the ordered seed `seeds/body_role_rule.csv` (mayor, president, president_pro_tem,
vice_mayor, chair, vice_chair, council_member, alderman, commissioner, supervisor, member, legislator, clerk, staff).
Name keys for matching are "first last" with suffixes, honorifics and middle initials dropped, and must be equal: there
is no fuzzy matching. Python twins (`ingestion.governance.roles`) are pinned by pytest; a parity run over 14,865 real
titles and names found no differences.

A past member stays with `is_current = false` and the end date the term gives (Tuscaloosa District 5 after
2026-09-18), so a vacancy shows as a vacancy and nobody is invented to fill it.

### Legistar, politely

The reader uses the same `PoliteClient` as the meeting reader: robots.txt honoured (webapi.legistar.com serves none,
which RFC 9309 reads as no rules), the open-navigator User-Agent, one request a second, and a 403/429 or challenge
page stops that portal as `blocked` with no retry. Office records carry a public office email, but no feature needs
it, so it is not stored. On 2026-11-28 all 24 portals we read meetings from answered; Dallas, Atlanta and
Minneapolis publish bodies but no current office records. The API returned server errors for about 20 minutes during
the run; the reader records those as `error` and a later run picks them up.

## Officials heard most recently (body_recent_speaker)

Captions carry no speaker labels, and officials almost never say "my name is", so the speaker layer (#1387) names
residents but hardly ever an official (4 of 152k speaker rows were `official_roster_match`). The chair and the clerk do
name officials at the moment they speak, so `python -m ingestion.youtube.official_mentions` (regex, no model) looks
for a title plus a roster surname of the meeting place's members and keeps only three shapes:

| Pattern | Real caption text (Tuscaloosa City Council, 2026) |
|---|---|
| roll_call | "voting with councelor Howard. >> Yes. >> Yes." / "voting on the application, Mr. Lanier. No. No." |
| chair_call | "Thank you, Zach. Mayor Maddox. >> Yes, sir." / "Councilman Busby. >> Yeah, I'll do these two." |
| self_intro | "this is Councilor Howard" |

A plain mention ("Mr. Henry will be here at 2:00") is not counted. Only names on the place's roster can match, so a
name heard in a meeting never makes anyone an official; a surname two members share needs the first name too. Caption
misspellings of a surname ("Laneir") are missed rather than guessed. The rows land in
`bronze.bronze_meeting_official_mention` with the seconds from the timed caption segments.

`body_recent_speaker` has one row per body × member heard in that body's meetings in the last 18 months: meetings
heard, moments, the last date and a YouTube link three seconds before the latest moment. Official self-introductions
already matched in `meeting_speaker_intro` count too. A member is shown with their seat on the place's primary body
(so a council member heard in a committee keeps their council role). Residents never appear: every row joins a
`body_membership` row.

On 2026-11-28: 3,812 recent transcripts in 482 places with a roster were scanned; 540 had a moment (5,474 moments);
212 body × member rows across 92 bodies in 46 places. Tuscaloosa: the mayor, Raevan Howard, Cassius Lanier, Lee Busby
and Richard Henry, across the council, its committees and Planning and Zoning.

## API and place page

- `GET /api/jurisdictions/{id}/bodies` (id = jurisdiction_id or Census geoid): each body with meeting count and date
  range, member count (distinct people with a current seat), members and roles (current, plus seats that ended in
  the last year so a vacancy reads as one), and officials heard recently. 404 for an unknown place; an empty list when
  we know no bodies.
- `GET /api/bodies/{id}?limit=`: the body with its place, members, officials heard and recent meetings.
- Each member carries `photo_url` and `biography` (its first 600 characters) from `person_government`, joined on
  `person_id`, or null when we hold none (#4398). On 2026-12-17 that was a photo for 61 of the 534 people with a current
  seat, and a biography for 6. The biography is served as the official published it, with a leading "Personal Profile"
  heading dropped (`served_biography`). One that mentions family (married, sons, daughter, parents and the like) is
  still shown, with `biography_names_family` true so it can be reviewed (owner, 2026-12-17, #4403; see
  [Privacy and data ethics](./privacy-and-data-ethics.md)).
- The four marts are on the `publish_public_serving` list with ODCS contracts. Their routes live in `api/main.py`, so
  `api.types.ts` (generated from `api.app`) does not change.
- The place's Government tab, `/jurisdiction/:jurisdictionId/government` ([Your town pages](./your-town-pages.md)), first shows the main body's current members as cards (#4398): photo, or initials when there is none or it won't load;
  name; role and district; "Also on" the place's other bodies they sit on; and the start of their biography with a link
  to their page, only when we hold one. Then it shows "Who governs `<place>`" (the heading names the place in
  the URL, the scope label) and "Officials heard most recently" with a play link to the YouTube moment and a link to
  the official's person page. `/bodies/:bodyId` shows the body with its place as the scope label, members and roles,
  ended seats, officials heard and recent meetings; the Close comes from Layout like every sub-page. Empty states say
  "not on file" instead of showing a number. Checked at Pixel 7 and 1440 by `web_app/e2e/who-governs.check.mjs`.

## Communities governed by a town or county (#2762)

A Census community with no government of its own (Arlington, VA, governed by Arlington County) has no bodies, so its
page used to show "No governing bodies on file". `jurisdictions.governing_jurisdiction_id` (#2753) names the town,
township or county that governs it, and the place page now uses it:

- `GET /api/jurisdictions/{id}/bodies` adds `governing_jurisdiction_id`, `governing_basis` (`town_or_township`,
  `county` or `consolidated_city`) and `governing_name` (the governing place's `display_name`, else its name). All
  three are null for a government. A served copy built before #2753 still answers, with them null.
- The place page says, in plain words, "Arlington is part of Arlington County", with a link to that government's
  page. The ⓘ explains that the Census Bureau treats Arlington as a community with no government of its own. A merged
  city-county reads "Davidson County is governed by Nashville (...)".
- Under that line, the page shows the governing place's "Who governs" section: its bodies, with their meetings on
  file and links to each body's meetings. It goes only one level, so a governing place's own governing place is
  never followed.
- Search is unchanged and still finds the community by its own name.

## Coverage (local warehouse, 2026-11-28)

Places are jurisdictions other than states. "Member with a role" = a current seat from a roster source (officials data,
council roster or Legistar; OpenStates chamber seats are counted separately: 7,387 seats on 100 chamber bodies in 50
states).

| State | Places with meetings | Places with ≥1 body | Places with ≥1 member with a role | Places with officials heard |
|---|---|---|---|---|
| AL | 100 | 104 | 13 | 4 |
| CA | 161 | 214 | 78 | 6 |
| NC | 138 | 139 | 5 | 2 |
| IL | 137 | 159 | 36 | 3 |
| OH | 155 | 160 | 11 | 1 |
| MA | 62 | 68 | 9 | 2 |
| TX | 149 | 175 | 41 | 1 |
| MN | 91 | 95 | 9 | 1 |
| MI | 91 | 103 | 13 | 0 |
| WI | 119 | 125 | 9 | 1 |
| NJ | 108 | 123 | 18 | 2 |
| **All** | 2,628 | 2,949 | 483 | 46 |

Rows after AL are the ten states with the most meetings on file.

What is missing:

- **Council members.** Most places' only member is a mayor from OpenStates. Only 23 places have three or more seated
  members on their primary body; in Alabama, Tuscaloosa (mayor + 6 seated, District 5 vacant since 2026-09-18) and
  Northport. The Alabama places with the most meetings (Mobile, Scottsboro, Homewood, Montgomery, Fairhope) have no
  roster. Follow-up: [#1472](https://github.com/getcommunityone/open-navigator/issues/1472).
- **Committee members.** Committees get members only from Legistar; elsewhere a committee shows "Members not on file".
- **Legistar people pages.** 2 of 2,197 Legistar members match a `person_government` row by exact name, so most have
  no person page yet (#1472).
- **Renamed bodies** appear twice (Tuscaloosa "Public Projects Committee" in 2020-2026 agendas and "Projects
  Committee" on YouTube since 2024) until an alias seed merges them (#1472).
- **Officials heard** depends on captions naming members; misspelled surnames are missed by design.

Sources blocked by terms or robots: none in this run. All 24 Legistar portals answered through the polite client
(Dallas, Atlanta and Minneapolis publish bodies but no current office records). The Legistar agenda/minutes PDF hosts
disallow crawlers in robots.txt and were not touched. No city roster page was fetched in this work; the council roster
scraper's existing curated rosters (Tuscaloosa, Northport, Boston, Kingsport) flow in through the officials data.

## Publish set

The API reads these through `public` (publish_public_serving). Nothing was written to Neon. When the owner publishes,
the relations to add to the Neon set are `governing_body`, `meeting_body`, `body_membership` and
`body_recent_speaker` (local sizes: 10,667, 168,227, 10,121 and 212 rows). They are on `CIVIC_SERVING` (#1486).

### Slim `public.meeting_body` (#1486)

The full 168,227-row mart (about 43 MB with indexes) stays in `gold`. `public.meeting_body` is a projection that does
not fit the Neon budget as is, so it serves, per body, the latest 25 meetings from the last 12 months, and always the
latest 1, so a quiet body is not empty. Seven columns only (`governing_body_id`, `meeting_body_id`, `meeting_title`,
`meeting_date`, `video_id`, `video_url`, `event_meeting_id`); `video_url` is NULL when it is the plain YouTube watch link
for `video_id` and the API rebuilds it. Totals live in `governing_body.meeting_count`, so the body page reads "showing
the latest N of `meeting_count`". `GET /api/bodies/{id}?limit=` now defaults to 25 and caps at 25.

## Which body governs a home (#244)

`POST /api/governing-body` with `{latitude, longitude}` (`api/routes/governing_body.py`) answers whether the city, the town or the
county governs a point, so a resident doesn't lobby a body with no say over it.

- **Point in polygon:** the U.S. Census Geocoder's `geographies/coordinates` (public, no key, current boundaries),
  with the layers Incorporated Places, County Subdivisions and Counties. We load no boundary files for this.
- **The rule (`pick_bodies`):**
  1. Inside an active incorporated place (Census FUNCSTAT `A`), the place governs: `basis: incorporated_place`.
  2. Outside every place, an active county subdivision (FUNCSTAT `A`, `B` or `C`: a town or township government)
     governs: `basis: town_or_township`.
  3. Otherwise the county: `basis: county`.

  A census-designated place is never a government. `county` is always returned too, because the county governs
  county matters either way.
- **Our ids:** the GEOIDs match `jurisdictions.geoid` (place 7 digits, county subdivision 10, county 5). A body Census
  matched that we don't hold comes back with the Census name and `jurisdiction_id: null`, never a guessed id.
- **Only a government of a place** (29 Dec 2026, [#5586](https://github.com/getcommunityone/open-navigator/issues/5586)): a
  school district and a city can have the same 7-digit number, so `lookup` reads cities, towns and counties only
  (`GOVERNING_TYPES`). Before, 201 of 71,976 places came back with a school district's name, Fort Worth among them.
- **Privacy (#4312, #4340):** we never ask for a street address, and a body that holds one is refused (422). The lookup is
  a `POST` whose body holds the device's point, so it is never in a link. There is no `GET` form. The answer is `no-store`.
  A failed Census call logs only the error's type, because a web error's text holds the whole Census link, point included.
- **The page:** `/who-governs` (`web_app/src/pages/WhoGovernsPage.tsx`, words in `web_app/src/utils/governingBody.ts`,
  location in `web_app/src/utils/devicePoint.ts`). The reader reads "Tuscaloosa County governs where you are" (the body's
  name first), one line on why (inside a city's limits, in a town or township, or unincorporated county land), and, when
  they differ, the county's line for county matters. Each body we hold links to its meetings page
  (`/jurisdiction/<id>/meetings`); a body with a null `jurisdiction_id` gets no link.
  - **A ZIP code** uses `GET /api/lookup/zip/{zip}`. When the ZIP crosses the city limits the reader picks the side the home
    is on. Otherwise the page says who governs "most of" that ZIP.
  - **A location** is the exact answer. It is rounded to about 11 meters in the browser before it is sent. A device that
    knows its place only to more than 250 meters gets no answer, because the reader could be across the city limits.
  - **Decision (owner, 17 Dec 2026, #4340):** the page took a street address until then. A ZIP with a pick, or the location,
    answers the same question, so the address box went.
  - **Same order as What's near my home (#4565):** "Use my location" first, then "Or enter your ZIP code", and each page
    links to the other ("What's near my home" for food, shelter or health care; "Who governs where I live" for whether the
    city or the county decides). Search's start offers it as whether your city, town or county makes the local
    decisions, never "who sits on" a school board, which this page doesn't answer.
- **Rate limit, no cache** (16 Dec 2026, cloud worker 1): `/api/governing-body` and `/api/governing-body/officials` share
  a rule of 20 lookups a minute per client, bursts of 5 (`rate_limit_config` in `api/main.py`), because each lookup
  calls the Census Geocoder once. Answers are deliberately not cached, in the response cache or in memory: a cache
  would keep the point, which the privacy rule forbids. A test holds both.
- **Live check near city limits** (16 Dec 2026, cloud worker 3): `tests/test_governing_body_live_244.py` runs the
  Census match and `pick_bodies` on eight public buildings in six states and pins the answer Census gave that day:
  Tuscaloosa and Northport (two cities across the river, one county), Las Vegas City Hall (`incorporated_place`) and
  the Strip (`county`: a Las Vegas address outside the city's limits, governed by Clark County), Cranberry Township, PA
  and Meridian charter township, MI (`town_or_township`; Okemos is a census-designated place, so it never governs),
  Newark, NJ and Edina, MN. Every point is a public building, never a home. It is marked `live`, so CI skips it; run it
  with `RUN_LIVE_TESTS=1 python -m pytest -q tests/test_governing_body_live_244.py`. A failure means Census boundaries
  moved or the layer rule broke. All eight passed on 2026-12-16.

## The officials of the body that governs a home (#245, first part)

`POST /api/governing-body/officials` with the same body plus `limit` (default 10) (`api/routes/governing_body.py`) answers who sits on
the body that governs a point, and how to reach them, so a resident can contact the people whose vote counts.

- **Which body:** the same resolution as `POST /api/governing-body` (described in the section before this one). A city or town gets its government's
  officials (`contact_official.office` `government` or `executive`), and unincorporated county land gets the county's
  officers (`office = 'county'`). The SQL is `api/routes/official_contacts.py`'s, so the two routes can't drift.
- **Matching the name:** Census's name loses its kind of place ("Testville city" → "Testville", `place_key`), and
  the county loses "County" or "Parish". The state is ours when we hold the body, else it is read from the GEOID's first
  two digits (`core_lib.jurisdictions.state_fips`).
- **What is served:** current officials who have an official phone or email on record, mayor or chair first, with
  their office, district, phone, email, the government's website and where an email was copied from. Officials are
  public in their role, and the site never contacts anyone itself (`AGENTS.md`, "Privacy and data ethics").
- **Empty and unavailable:** no officials on record gives an empty list and a note that says so. An unpublished
  `contact_official` or an unknown state gives `available: false`. Nothing is filled in.
- **Not yet:** which council district the home is in. That needs council district boundaries, so every seat is
  listed with its district as recorded, and the note says so. State legislators are not returned either.
- Tests: `tests/test_api_governing_body_officials_245.py`. The point is never stored or logged, and both routes are
  on the response cache's never list.

## Read meetings each official spoke in (#4677)

Rules-only official turn-to-roster matching (`int_meeting_turn_roster_match`, `body_member_speaking`), the 20-meeting
minimum before showing counts or shares, and the `MemberCards` display live in
[Read meetings each official spoke in](body-member-speaking.md).

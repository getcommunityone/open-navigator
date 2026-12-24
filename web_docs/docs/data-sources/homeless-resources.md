---
title: Homeless shelters, food pantries and health centers
sidebar_label: Homeless resources
description: How CommunityOne Navigator loads homeless shelters, food pantries, women's shelters, transitional housing and health centers, how each tag is set, and what is left out.
---

# Homeless shelters, food pantries and health centers

The warehouse table `homeless_resource` lists places where people facing homelessness can get help: shelters, food
pantries, women's shelters, transitional housing and health centers. Each place carries service tags. The sources
are the national directories that the
[National Coalition for the Homeless resource page](https://nationalhomeless.org/regions-resources/) points to.
Issue: [#2285](https://github.com/getcommunityone/open-navigator/issues/2285).

## Sources

| Source | What it gives | How we load it |
|---|---|---|
| [HomelessShelterDirectory.org](https://www.homelessshelterdirectory.org/) | About 14,200 shelters, food pantries and other services, with coordinates and the site's own service flags | `python -m ingestion.shelters.directory` |
| [HRSA health center sites](https://data.hrsa.gov/) ("Health Center Service Delivery and Look-Alike Sites") | About 18,400 active community health center sites (FQHCs and look-alikes). They see anyone, on a sliding fee. | `python -m ingestion.shelters.hrsa` |
| [Feed America](https://feedam.org) open food directory (HSDS 3.0, CC BY 4.0) | About 275,000 food-assistance listings, of which about 54,400 are kept (#4281). We keep food pantries, food banks, mobile pantries, soup kitchens, community fridges, emergency food, delivered meals, and SNAP, WIC and state benefit offices (tag `benefits_help`). School and summer meal sites and health centers (already from HRSA) are left out. | `python -m ingestion.shelters.hsds --source feedam` |
| Government open-data shelter layers (listed in the `shelter_open_data_layer` seed) | About 870 shelters from 26 ArcGIS layers that city, county and state agencies publish themselves (for example Baltimore, Los Angeles County, Oregon and Georgia DCA). Each row credits its agency. A domestic violence shelter layer, or a row whose own categories say domestic violence services, has its location withheld. Rows with no name are left out. | `python -m ingestion.shelters.open_data` |
| [womenshelters.org](https://www.womenshelters.org/) | About 1,450 women's shelters and domestic violence programs in all 50 states and DC. Every row is tagged `women` and `shelter`. Most are domestic violence programs, so their location is withheld. The site shows street addresses only as images, so no row has a street address. Rows are placed by city name (`placed_by = 'city_name'`). | `python -m ingestion.shelters.womenshelters` |

HomelessShelterDirectory's city pages load their listings from the site's own JSON endpoint. The loader asks it for
ten listing ids at a time, two seconds apart, identified as `open-navigator`. The site has no robots.txt and no
terms of use (checked 2026-12-07). A 403 or 429 stops the run. If a connection fails behind the VPN, it is retried
once on the home line (`scrapers.net.direct`, #2014). Progress is saved, so a stopped run picks up where it left
off. HRSA's file is public U.S. government data, downloaded once per run.

womenshelters.org has no data feed, so its loader reads the public state, city and listing pages that its
robots.txt allows, one page every two seconds, identified as `open-navigator`. A 403 or 429 stops the run, and
progress is saved. It keeps only the organization's own listing fields. Visitors' questionnaire answers and comments
are never read. Each street address is shown only as an image, which keeps it from being copied. We respect that, so
the image is never read and `address` stays null. City, state, ZIP and phone are kept.

transitionalhousing.org (#2288) is read the same way, with one difference: its robots.txt sets `Crawl-delay: 10`
and disallows `/li/` (the detail pages). The loader waits 10 seconds between requests, never requests `/li/`, and
reads the listings from the schema.org `LocalBusiness` JSON-LD on each city page (name, street, city, state, ZIP,
phone, image, description). The `/li/<slug>` links beside each block give the listing its id
(`bronze.bronze_transitionalhousing_listing`, PK `listing_slug`). A city page whose links and blocks differ in
number is skipped and retried on the next run. No email is kept. About 1,800 pages, so about 5 hours.
Dbt staging, the `th:` rows in `homeless_resource` and the cross-source duplicate link are the next steps on #2288.

Credit the source in the row's `attribution` column wherever a row is shown. Feed America asks for
"Data from Feed America, feedam.org, EIN 92-1761881", linked to https://feedam.org.

The Feed America loader reads any [Open Referral HSDS 3.0](https://docs.openreferral.org) feed, the format many
211s use, so a 211 feed can be added as another `--source` once we have access (#2311). HSDS `contacts` (named
staff) are never fetched.

## Health centers on the site

HRSA's sites (tag `health_care`) show under Health care in "Get help here" on each place page. Each one shows its
source and as-of date (`last_updated_at`, served as `as_of`), and "Call to confirm hours", because hours and openings
change. The call script starts "I'd like to book a visit" (see [Take action](../development/take-action.md)). The
site never claims a visit is booked.

## Tags

A tag is set only when the source supports it. Otherwise it is false, never guessed.

| Column / tag | Set when |
|---|---|
| `is_shelter` / `shelter` | Every row from a government shelter layer; the directory lists it as a shelter, or flags emergency, day, men's, women's, family or domestic violence shelter, or the name says "shelter" |
| `is_food_pantry` / `food_pantry` | The directory flags a food bank, soup kitchen or bag lunch, or its type is food bank, or the listing says "food pantry", "food bank" or "soup kitchen" |
| `serves_women` / `women` | The directory's women's flag, or "women" in the name |
| `allows_pets` / `pets_allowed` | The listing's own text says pets are allowed or welcome, that it's pet-friendly, or that it offers pet shelter or foster care. A "no pets" sentence turns the tag off. No source has a pets flag, so this tag misses places that take pets but don't say so. |
| `has_health_care` / `health_care` | Every HRSA health center, and directory listings with the medical flag |
| `is_transitional_housing` / `transitional_housing` | The directory's transitional flag, or "transitional housing/living/program" in the text |

`service_tags` also lists `men`, `families`, `youth`, `veterans`, `domestic_violence`, `day_shelter`,
`soup_kitchen`, `mental_health`, `substance_use` and `legal_aid` from the directory's flags. Filter with
`service_tags @> array['women']`.

Each place is put in its county and city by point-in-polygon on Census boundaries, as is done for the ALPR cameras.
`jurisdiction_id` is the city when the place is inside one, else the county.

## What is left out, and why

- **Personal data.** The directory's endpoint also returns the submitter's user id, session and IP address, which
  belong to the directory's own users. It also returns a `contacts` blob of phone numbers and emails scraped from
  data-broker sites. The loader keeps neither, and a unit test checks this. It does keep the shelter's own listed
  contact name, email and fax in bronze and staging, because staff acting in their role are public (#2299). The
  gold table `homeless_resource` doesn't serve them. User reviews and Q&A are never fetched.
- **Domestic violence shelter locations.** These shelters keep their location confidential to protect the people
  staying there. For a place the directory flags as a domestic violence shelter, or whose name or description says
  "domestic violence" or "domestic abuse", `address`, `latitude` and `longitude` are null and `location_withheld`
  is true. The city, ZIP, county, jurisdiction and phone stay, so the shelter can still be found by area and reached
  by phone. Its point is used only to place it in a county and city, and is never published.
- **Feed America listings with no evidence of food (#4281).** Its catch-all `food-pantries` category also holds hospices,
  dialysis centers, apartment blocks and supermarkets. A listing in that category alone is kept only when it has a web
  page of its own or its name says food (pantry, food bank, soup kitchen, meals and the like; dbt macro
  `name_says_food`). Any other food category is kept as before. This took the kept listings from about 156,000 to
  54,387 on 17 December 2026. Bronze keeps every listing.
- **Emails in descriptions.** Any email address in a listing's description is removed in staging. We keep the
  organization's phone and website.
- **HUD Find Shelter** (`hud.gov/findshelter`). It has no data of its own: the page runs a Google Places search in
  the browser with HUD's Google key. Copying it would copy Google's data under HUD's key, so we don't.
- **Pet-friendly shelter directories** (Pets of the Homeless, My Dog Is My Home, Safe Havens for Pets, Pet Help
  Finder, DomesticShelters.org). We link to them and don't load them. Their terms and our data requests (#2569, #2574)
  are listed in [citations](citations.md#pet-friendly-shelters-linked-not-loaded).
- **foodpantries.org, shelterlistings.org**. Sister directories of womenshelters.org. They are follow-up work:
  [#2288](https://github.com/getcommunityone/open-navigator/issues/2288). transitionalhousing.org now lands in bronze
  (see above) and is not yet in `homeless_resource`.

## Geocoded addresses

Some sources give a street address but no coordinates. `python -m ingestion.geocode.backfill_homeless_resources`
sends those addresses to the free [US Census batch geocoder](https://geocoding.geo.census.gov/) and stores one row per
resource in `bronze.bronze_homeless_resource_geocode` ([#2678](https://github.com/getcommunityone/open-navigator/issues/2678)).
`homeless_resource` uses that point only when the source gave none.

- Withheld locations, and addresses that say the place is private ("Not disclosed", "Confidential"), are never sent.
- A no-match is stored so the next run skips it; `--retry-misses` tries again. On 8 December 2026, 106 of 395
  addresses matched (29 of them shelters). Most misses are PO boxes, which are mailing addresses with no location.
- **A shared point is the middle of a ZIP code (#4281).** Feed America gives many listings the same point, the middle of
  their ZIP code. A point shared with a different street number is not served as the listing's location, so no
  distance is given to it. It still places the listing in its city and county (`placed_by = 'zip_center'`), and the
  address goes to the Census geocoder like any other. On 17 December 2026, 4,431 of 4,897 such addresses matched.
- Women's shelter listings that give only a city (about 845) are not geocoded or placed at the city's centre. Many are
  domestic violence shelters, and the source leaves the address out.

## Where inside the building

`where_inside` (#2581) is the suite, floor, unit, room or named building that the source wrote into the address, as
written: "Suite 201", "STE 1A", "2nd Floor", "North Pavilion". The dbt macro `address_where_inside` takes it from the
end of the address. It is null when the address names none, and for a withheld (domestic violence) location. Nothing
is inferred.

In a query of the local warehouse on 8 Dec 2026, it was found for about 1,900 of 18,400 HRSA health center sites,
1,200 of 54,400 Feed America listings (17 Dec 2026), 400 of 14,200 HomelessShelterDirectory listings and 8 government open-data
shelters. womenshelters.org rows have no street address.

The help card shows it once, as "Inside: Suite 201", and the address line above it leaves it out. A text sent to
someone keeps the full address. The help agent's `find_help` places carry it, and "Know before you go" says to use it,
or to ask at the main entrance or information desk when there is none.

Hospitals aren't in this table yet. A building's own floor maps are a follow-up (#2581).

## Faith-based providers (#2319, #3712)

Churches and other faith-based organizations run many shelters, food pantries, clinics and recovery programs. They are
listed like any other provider, and the site and the `find_help` MCP tool show a neutral label next to the name:
"Faith-based (Catholic Charities)", or just "Faith-based" when no network is named. Nothing is ranked, coloured or
filtered by it, and we make no claim about who a provider serves unless its source says so.

Three columns on `homeless_resource` carry it:

| Column | Meaning |
|---|---|
| `is_faith_based` | `true` when any of the three bases below matches the organization; `null` when unknown. Never `false`: an unmatched listing tells us nothing. |
| `faith_affiliation` | The named network the name matched (Catholic Charities, The Salvation Army, Society of St. Vincent de Paul, Jewish Family Services ...); `null` when none is named. Preserved even when a stronger basis sets `faith_basis`. |
| `is_place_of_worship` | `true` when the name has a word for a place of worship of any faith (seed `place_of_worship_rule`, #4319), such as church, synagogue, mosque or gurdwara; `null` when unknown, and for schools and HRSA health centers named after one. An agency such as Catholic Charities is faith-based but not a place of worship. It never says which faith. `GET /api/homeless-resources?place_of_worship=true` returns only these, A to Z, without withheld locations. |
| `faith_basis` | How we know, in precedence order: `source_category`, `irs_church_or_religious`, or `name_match` (`owner_reviewed` is reserved for a reviewed list). Null when `is_faith_based` is null. |

### Precedence order

When more than one signal matches an organization, macro `faith_based_flag` records the strongest basis in this order:

1. **`source_category`** — the source directory's own category or taxonomy (`listing_type` for HomelessShelterDirectory,
   `location_setting` for HRSA, `taxonomy_term_ids` for HSDS/Feed America) names a faith-based or religious category
   (faith-based, church, religious, ministry, synagogue, mosque/masjid). None of the five currently loaded directories
   populate a faith-specific category yet (0 rows on 15 Dec 2026), so this activates automatically as soon as an HSDS or
   211 feed includes one.
2. **`irs_church_or_religious`** — the organization matches a record in the IRS Exempt Organizations Business Master
   File (`bronze_organizations_nonprofits_irs`) with foundation code `10` (church) or NTEE major group `X`
   (religion-related). To avoid cross-city collisions on generic names, a match requires the same `state_code`, the same
   trimmed case-insensitive organization name, and either the same city or the same 5-digit ZIP code. On 15 Dec 2026,
   this matched 3,211 listings (722 of which had no name-rule match).
3. **`name_match`** — a rule from the seed `faith_based_org_rule` matches the organization's cleaned name (26,800
   additional listings on 15 Dec 2026):
   - **network**: a named network, which sets `faith_affiliation` (`\mcatholic charities\M`).
   - **word**: an unambiguous word (church, parish, ministries, synagogue, mosque or masjid, Catholic, diocese,
     gospel), with no affiliation.
   - **exclude**: cut out of the name before matching, to drop false positives: a street ("Church St", "Church Road"),
     a place ("Falls Church", "Churchill County"), and "parish" in Louisiana, where a parish is a county.

Ambiguous words such as "mission", "temple", "grace" or "faith" are not name rules: "Mission St" and "Mission Viejo"
are places, so a name like that stays `null` unless backed by a source category or an IRS church/religious record. The
dbt test `tests/assert_faith_based_org_rule_cases.sql` checks all three bases, precedence order, known positives and
known false positives; add a case there with every new rule.

This flags organizations, which are public. It never infers or tags any person's religion (AGENTS.md, "Privacy and
data ethics").

## Health centers near a ZIP code (#2375)

`GET /api/health-centers/nearby?zip=&limit=&radius_miles=` (`api/routes/health_centers_nearby.py`) returns the nearest
listings tagged `health_care`, nearest first, in the same shape as `/api/homeless-resources` with `distance_miles`
(defaults: 10 results within 25 miles). The search point is the ZIP's centroid from `public.zip_centroid` (one row per
Census ZCTA, PK `zip`, from the Census gazetteer, public domain). A ZIP is an area, not the reader's location, and it is
used for that query only: it is not stored, logged or put on a trace span.

- A ZIP the gazetteer doesn't list: no results and a note. We never search around a guessed point.
- Until `zip_centroid` is published the route answers `available: false`.
- **`zip_centroid`** (dbt mart, published to `public` and Neon; #2375, 2026-12-16): one row per ZCTA. `zip` (PK, 5
  characters, leading zeros restored), `latitude` and `longitude` (the gazetteer's internal point), and `state_code` /
  `state` from the HUD USPS ZIP-county crosswalk (the state with the ZIP's largest residential share; null when HUD
  has no row, since the gazetteer has none). It reads `bronze.bronze_jurisdictions_zcta`, which the existing loader
  `python -m ingestion.census.gazetteer --types zcta` fills from the cached Census file, and
  `bronze.bronze_jurisdictions_zip_county`. Until either bronze table exists the model reads an empty stand-in, so a
  build never fails.
- To publish it: run that load if the ZCTA table is empty, then the dbt rebuild (the owner's step).

## API

`GET /api/homeless-resources` serves `public.homeless_resource` (#2289). It's the lookup the help agent (#2294)
uses. Give exactly one place:

| Parameter | What it does |
|---|---|
| `jurisdiction_id` | Places whose city, county or jurisdiction is this one |
| `lat`, `lon`, `radius_miles` | Places within the radius (default 10, at most 100 miles), nearest first, with `distance_miles` |
| `state` | Places in a state (2-letter code) |
| `tag` | Narrows to a service: `shelter`, `food_pantry`, `women`, `pets_allowed`, `health_care`, `benefits_help` and the other `service_tags`. Repeat it to require several. |
| `limit` | At most 200 (default 50) |

Each item has `where_inside` (above), and `is_faith_based` and `faith_affiliation` (#2319, above). A served copy
built before a column (#2581, #2319) lacks it; the API then returns it as null.

Each item gives its `source`, `source_url` and the `attribution` to show with it.

- **Domestic violence shelters:** they come back for a city, county or state search, with their phone, but never with
  an address, coordinates or a distance.
- **No results:** an empty answer says to call 211.
- **Coordinates:** `lat` and `lon` are used for the query only. They are not stored, logged or put on a trace.

Example: `/api/homeless-resources?lat=33.21&lon=-87.57&radius_miles=10&tag=food_pantry`.

On the site, each place's Community tab (`/jurisdiction/:id/community`) has a "Get help here" section (#2314). It is one list and one clustered map layer
for one kind of help at a time: Shelter, Food, Health care, Women or Pets allowed. The kind is in the URL
(`?help=food_pantry`). Each row credits its source. A domestic violence shelter shows its phone and city only, with
no pin. When nothing is listed, the section says to call 211.

## Meetings that name a place

`place_meeting_mention` links these places to the meetings of their own city or county that name them. Each link
carries a quoted excerpt with the name highlighted, and domestic violence shelters are never linked (#2317). The
method and its precision are in [Linking meetings to the places we map](../development/place-meeting-mention-design.md).

## Refresh

```bash
python -m ingestion.shelters.directory      # resumes; about 75 minutes for a full sweep
python -m ingestion.shelters.hrsa
python -m ingestion.shelters.hsds --source feedam   # about 30 minutes, one request a second
python -m ingestion.shelters.open_data              # 26 layers, about a minute
python -m ingestion.shelters.womenshelters          # resumes; about 4 hours at 2 s a page
python -m ingestion.shelters.transitionalhousing    # resumes; about 5 hours at the site's 10 s Crawl-delay
cd dbt_project && dbt build --select stg_shelter_directory__listing stg_hrsa__health_center_site stg_hsds__service_location stg_womenshelters__listing homeless_resource
```

The table is built in `gold`. Serving it in `public` and showing it on a map is [#2289](https://github.com/getcommunityone/open-navigator/issues/2289).

## The Health center locations map (#2960)

The Access to health care story map (`access-to-health-care`, topic 100144) has a **Health center locations** tab
(`?layer=health`). Comments stays the default tab. The tab draws every HRSA health center site in
`public.homeless_resource` (`resource_type = 'health_center'`, 18,129 with coordinates on 9 Dec 2026), clustered in the
database like the camera layer: `GET /api/health/center-clusters?bbox=&zoom=&state=` returns a count and mean position
for each grid cell of several sites (`clusters`) and the full record for each cell of one (`points`: name, address, city,
state, ZIP, phone, website as HRSA has them; an empty field is left out, never filled in). `GET /api/health/center-states`
gives each state's bounds so a state's map opens fitted to its sites. The tab works on the national map and on a drilled
state, and credits the [HRSA Data Warehouse](https://data.hrsa.gov/data/download). A site with no coordinates is not
drawn or counted.

## Meeting counts on the Access to health care story (#2960)

The headline said 14,627 meetings and the map said 10,075. The headline read the browse transcript-count mart (every
transcript linked to the topic, dated or not); the map read `topic_meeting_year` (meetings with a dated transcript, the
same source as `/api/topics/yoy`). Both now read `topic_meeting_year` (`/api/topics/{id}/caption-facts` takes the nation's
count as the sum of its states, as the v4 topics already did, #2592), so the headline and the map agree at 10,075. A
CivicSearch theme with no `topic_meeting_year` rows still falls back to the browse mart. These are plain sizes; any
claim that a topic is rising or falling still uses a share of recorded meetings.

The map no longer waits for the quotes: `GET /api/topics/{id}/states?quotes_per_state=0` returns the counts alone (about
0.2 s) and the map draws from it; the hover quotes load in a second request (`quotes_per_state=3`, 1 to 6 s, because it
reads every matched transcript row).

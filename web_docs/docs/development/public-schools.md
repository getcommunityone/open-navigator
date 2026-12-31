---
title: Schools data
sidebar_label: Schools data
description: The table behind a town's Schools tab, how a school is tied to a town, and how older board meeting recordings are shown.
---

# Schools data

Issue [#4221](https://github.com/getcommunityone/open-navigator/issues/4221). A town, county or school district has a Schools
tab when we hold public schools for it. School locations on a map come with
[#4222](https://github.com/getcommunityone/open-navigator/issues/4222).

## The table

`public_school` (dbt, `gold`, published to `public`) has one row per open public school in the federal directory, the NCES
Common Core of Data. Closed, inactive and future schools are left out.

| Column | Meaning |
|---|---|
| `ncessch` | Primary key: the NCES school id. |
| `jurisdiction_id` | The city or town in the school's street address, matched by name within its state. |
| `school_district_jurisdiction_id` | The district that runs it, by NCES district id. Empty for a charter or other operator with no district page. |
| `county_jurisdiction_id` | The town's county when it has only one, else the county with most of the district's land. |
| `latitude`, `longitude` | The school's point, from the NCES EDGE public school geocodes for the same school year (#4222). Null when the file has no point. |
| `school_year_start` | The first calendar year of the directory's school year. |

A postal city can reach past the city limits, so "Schools in Tuscaloosa" means schools with a Tuscaloosa address. The page
says so. Private schools aren't in this directory, and the page says that too.

The table is about buildings and offices. It holds nothing about students.

### Where the points come from (#4222)

`python -m ingestion.nces.school_geocodes` loads the NCES EDGE "Public School Geocodes, 2024-25" file
(`https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICSCH_2425.zip`, public domain) into
`bronze.bronze_nces_school_geocode`, one row per school (PK `schoolyear, ncessch`), as text. The zip is fetched once as
`open-navigator` and kept in `data/cache/nces/edge_geocode_publicsch_2425/`. Its `.TXT` has no header row; the columns are
the ones its `.xlsx` names, and a name holding a pipe is quoted. On 2026-12-18 it gave a point for all 102,178 schools, and
every one of the 100,237 open schools in `public_school` has one, so no Census geocoder pass was needed. The map layer and
the town's Schools map come next under #4222.

## The addresses

- `GET /api/places/{id}/schools`: the districts, the schools and the school year. `?summary=true` gives only the total, which is
  what the tabs ask for.
- `GET /api/places/{id}/recordings?limit=`: every public meeting of one place we hold a recording of, newest first.
- `GET /api/lookup/school?q=&state=&near_state=&near_city=&limit=`: the schools a search names (next section).

## Schools in the search (#5832)

A search for "Buhl Elementary" used to offer a parent-teacher group and other schools' meetings. The results page now shows the
school over the results (`SchoolsNamed`), with its kind, town and state and "Run by Tuscaloosa County School District", and its
card opens that district's page, where the school board's meetings are
([#5832](https://github.com/getcommunityone/open-navigator/issues/5832)). Buildings and offices only: no principal, teacher or
student is read or shown.

- **When it shows:** the words have to name a school, with a school word ("elementary", "middle", "high", "school", "academy",
  "secondary", "charter", "montessori", "preparatory", "preschool", "learning center") after a word of its own. A New York City
  number does too ("P.S. 12"). "elementary", "parks", "high school" and "new high school" show none. Neither does a name alone
  ("Lincoln"), nor a school named only in everyday words ("Community High School").
- **What that leaves out:** 10,607 of the 100,237 schools (31 December 2026) show nothing when the directory's own name is
  typed, because it has no such word ("Golden Ridge", "Riley Early Childhood Center"); 5,985 of them are regular schools. Many
  such names are also towns, parks or programs. Most are found with "school" added: "Golden Ridge School".
- **What matches:** whole words from the start of the name, however either side is written: "Lincoln El Sch" is Lincoln Elementary
  School, "St. Mary's" is Saint Marys, "S T E M Academy" is STEM Academy, and "Senior High" is a high school. "Buhl School"
  finds Buhl with any ending: elementary, middle or high.
- **Where:** a search held to a state or a town lists the whole state's schools, and the heading says "in Alabama". A state typed
  after the name ("Buhl High School, Idaho", "Lincoln Elementary in Alabama") does the same. Without either, it is the whole country.
- **How many:** three at first, up to 50 with **Show more**. The heading's number counts every match. Names that match in full
  come first, then the reader's own town, then their state. When the words say only "school" ("Central School"), every ending is
  the same name, so the reader's town and state come first.
- **When only the school matched:** the box under its card says "Nothing else found for …", not "Nothing found". The same goes for
  a town's card.
- **No district page:** 8,277 of the 100,237 schools (31 December 2026) are run by a charter group or another operator we have no
  page for. The card names who runs it, says we have no page, and links nowhere.

The table has a trigram index on the name in small letters for this lookup, built the next time dbt builds `public_school`. Until
then a lookup reads the whole table: about 0.06 to 0.16 seconds on a busy local database, and 0.5 or more when the table isn't
in memory yet.

## Older recordings

The Meetings page's latest list reaches back 180 days for a meeting nobody has analysed. A district recorded only before that
used to say it had no recorded meetings. It now lists those recordings from `meeting_body_type`. "No recorded meetings" shows
only when there are none at all.

A school channel also posts concerts, award nights and podcasts, and their titles can name a student. So a district's
recording is listed only when its title names a meeting of a board or committee, it is shown as "School board meeting" or
"Committee meeting" with its date, and the title itself is never served. A real meeting with an unusual title is left out.

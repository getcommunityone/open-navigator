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
| `school_year_start` | The first calendar year of the directory's school year. |

A postal city can reach past the city limits, so "Schools in Tuscaloosa" means schools with a Tuscaloosa address. The page
says so. Private schools aren't in this directory, and the page says that too.

The table is about buildings and offices. It holds nothing about students.

## The addresses

- `GET /api/places/{id}/schools`: the districts, the schools and the school year. `?summary=true` gives only the total, which is
  what the tabs ask for.
- `GET /api/places/{id}/recordings?limit=`: every public meeting of one place we hold a recording of, newest first.

## Older recordings

The Meetings page's latest list reaches back 180 days for a meeting nobody has analysed. A district recorded only before that
used to say it had no recorded meetings. It now lists those recordings from `meeting_body_type`. "No recorded meetings" shows
only when there are none at all.

A school channel also posts concerts, award nights and podcasts, and their titles can name a student. So a district's
recording is listed only when its title names a meeting of a board or committee, it is shown as "School board meeting" or
"Committee meeting" with its date, and the title itself is never served. A real meeting with an unusual title is left out.

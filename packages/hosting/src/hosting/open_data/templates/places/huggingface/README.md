---
license: cc-by-4.0
language:
- en
pretty_name: US Local Government Websites and Public Bodies
tags:
- civic
- government
- local-government
- open-data
- fips
configs:
- config_name: us_local_jurisdictions_portals
  default: true
  data_files: us_local_jurisdictions_portals/*.parquet
- config_name: us_local_governing_bodies
  data_files: us_local_governing_bodies/*.parquet
---

# US local government websites and public bodies

**Counties, cities, towns, school districts and some states with a website that worked when we opened it, and the councils, boards and
commissions on record for them.** Release $version. The tables join on `jurisdiction_id` and carry Census codes, so you can
map them.

**No transcripts.** This dataset holds no meeting transcripts, captions, quotes or long text, and it
lists no officials or residents.

For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

## What is in this release

$coverage

This release has places and public bodies only. Officials and local decisions are left out until they have been checked.

## Start here

```python
from datasets import load_dataset

repo = "CommunityOne/us-local-government-actions"
places = load_dataset(repo, "us_local_jurisdictions_portals", split="train", revision="$version").to_pandas()
bodies = load_dataset(repo, "us_local_governing_bodies", split="train", revision="$version").to_pandas()
bodies.merge(places[["jurisdiction_id", "display_name", "website_url"]], on="jurisdiction_id", validate="m:1")
```

Join on `jurisdiction_id`. Don't join on `geoid` alone: a city and a school district can share one. Keep `fips` and
`geoid` as text, because many start with a zero.

## Please read before you count anything

- **This isn't a full list of governments.** A place is here only when its website was up at our last check and, unless it is
  a government address such as `.gov`, its page names the place. A missing place tells you nothing about that place.
- **Some school districts share one website**, because one office runs several districts. Count districts by
  `jurisdiction_id`, not by `website_url`.
- **Some government sites turn automated visits away.** We list a `.gov` site that answered that way, because it is running
  and nobody else can hold that name, but we haven't read its page. For other sites that won't answer us, we read the
  Internet Archive's copy from the last six months, and `verified_date` is the day of that copy.
- **A missing body isn't a "no".** Most places here have no body listed, because we haven't read a record that names one. A place
  can have a planning board listed and no council, because we found a record of only one of them.
- **Don't rank places by row counts.** More bodies usually means we read more records there.
- **Software matched websites to places, and people have checked only some of them.** A few may be wrong or out of date.
  `verified_date` is the day (UTC) our last check of the site got through, not a promise that it still works.
- `agenda_portal_url`, `platform` and `video_archive_url` are empty in this release. We haven't checked those links yet.
- `ocd_id` is empty for most rows, where we found no match. `fips` gives one county, though some cities lie in several.
- Being listed is not an endorsement.

## Where it comes from

| Part | Source |
|---|---|
| Places and Census codes | U.S. Census Bureau (public domain) |
| City, town and county websites | The governments' own public addresses, found through the .gov domain registry (CISA), the Census Bureau, Wikidata, Wikipedia, states' directories and associations of governments, then checked by us |
| School district websites | National Center for Education Statistics (public domain) |
| Public bodies | Governments' own meeting calendars, agendas and minutes, and CivicPatch (CC0) |
| OCD IDs | Open States (CC0), in the [Open Civic Data](https://github.com/opencivicdata/ocd-division-ids) format |

To correct or remove an entry, open a discussion here or write to us through
[communityone.com](https://www.communityone.com).

## Columns
$columns

## Updates and versions

Releases are named by month, such as `v2026.12`. A published version never changes: a correction gets a new number, such
as `v2026.12.1`. Use `revision=` to keep your results repeatable.

## License and credit

Data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Schemas, checks and scripts: MIT.

> CommunityOne. US Local Government Websites and Public Bodies, $version. CC BY 4.0.

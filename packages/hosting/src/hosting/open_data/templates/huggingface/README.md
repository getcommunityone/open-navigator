---
license: cc-by-4.0
language:
- en
pretty_name: US Local Government Portals, Officials and Actions
tags:
- civic
- government
- local-government
- open-data
- fips
- ocd-id
configs:
- config_name: us_local_jurisdictions_portals
  default: true
  data_files: us_local_jurisdictions_portals/*.parquet
- config_name: us_local_governing_bodies
  data_files: us_local_governing_bodies/*.parquet
- config_name: us_local_officials_roster
  data_files: us_local_officials_roster/*.parquet
- config_name: local_action_index_flock_alpr
  data_files: local_action_index_flock_alpr/*.parquet
- config_name: local_action_index_data_centers
  data_files: local_action_index_data_centers/*.parquet
- config_name: local_action_index_health
  data_files: local_action_index_health/*.parquet
---

# US local government portals, officials and actions

**Which local governments have acted on license plate readers, data centers and public health, with a link to each
government's own record.** Release $version. Every table joins on `jurisdiction_id` and carries Census and Open Civic
Data IDs, so you can map it.

**No transcripts.** This dataset holds no meeting transcripts, captions, quotes or long text of any kind. Each row is a
short set of facts and a link.

For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

## What is in this release

$coverage

## Start here

```python
from datasets import load_dataset

repo = "CommunityOne/us-local-government-actions"
places = load_dataset(repo, "us_local_jurisdictions_portals", split="train", revision="$version").to_pandas()
actions = load_dataset(repo, "local_action_index_data_centers", split="train", revision="$version").to_pandas()
actions.merge(places[["jurisdiction_id", "jurisdiction_name", "website_url"]], on="jurisdiction_id", validate="m:1")
```

Join on `jurisdiction_id`. Don't join on `geoid` alone: a city and a school district can share one. Keep `fips` and
`geoid` as text, because many start with a zero.

## Please read before you count anything

- **A missing place isn't a "no".** It means we have no action on file for it. We don't cover every government, and the
  ones we cover are not a random sample.
- **Don't rank places or read a trend from row counts.** More rows usually means we read more records there.
- `outcome` is `not_recorded` when the record doesn't say. We don't guess.
- `camera_count` and the dollar columns are filled only when the linked record states the figure. Empty means it doesn't.
- `ocd_id` is empty where we found no match. `fips` gives one county, though some cities lie in several.
- Officials change. `as_of_date` is the day we last checked the page, not a promise that the person still serves.
- Being listed is not an endorsement of any person, company or government.

## Where it comes from

| Part | Source |
|---|---|
| Places and Census IDs | U.S. Census Bureau (public domain) |
| OCD IDs | [Open Civic Data division IDs](https://github.com/opencivicdata/ocd-division-ids) |
| Websites and portals | Each government's own site and its meeting portal |
| Officials | The government page in `official_profile_url` |
| Actions | The agenda, minutes, ordinance, contract, notice or recording in `official_source_url` |

Some actions were first found by software that reads public meeting records. No row is released without a link to the
government's own record and the date that link was checked.

## Personal information

Officials are listed in their public role only: name, title, body, seat, term, official page and office email. There are
no home addresses, phone numbers, personal emails, party labels, photos or biographies, and no members of the public. To
correct or remove an entry, open a discussion here or write to us through
[communityone.com](https://www.communityone.com).

## Columns
$columns

## Updates and versions

Releases are named by month, such as `v2026.12`. A published version never changes: a correction gets a new number, such
as `v2026.12.1`. Use `revision=` to keep your results repeatable. Releases come out when a new set of rows has been checked, not on a fixed day.

## License and credit

Data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Schemas, checks and scripts: MIT.

> CommunityOne. US Local Government Portals, Officials and Actions, $version. CC BY 4.0.

Camera locations from OpenStreetMap or DeFlock are not in this dataset. They are under the ODbL, which has its own rules
if you publish a combined database.

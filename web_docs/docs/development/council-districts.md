---
title: Council districts
description: How a town's Government tab answers "Which council district am I in?" from the city's own published map, and how to add the next city.
---

# Council districts

A reader on a town's Government tab (`/jurisdiction/:jurisdictionId/government`) can find their council district: they
tap a spot on the map, or press **Use my location**. The page names the district and its council member, with Call,
Email and the city's own page for the district, plus where the district votes in council elections when the city lists it.
Issue: #4218. Owner's ask, 2026-12-17: "add an item to the maps for all the cities so residents can determine what
district they are in."

## Privacy

The point is tested against the district shapes in the browser (`districtAt` in `web_app/src/lib/councilDistricts.ts`).
It is never sent to our API or stored. We never ask for a street address (#4340).

## Where the shapes come from

Only from the city's own published map layer, never drawn or guessed by us. Each city is one row in
`dbt_project/seeds/law_area_boundary_layer.csv` with `boundary_kind = council_district`, loaded by the same loader as the
city's other published layers:

```bash
python -m ingestion.law_areas.boundaries --layer tuscaloosa-council-districts
```

| City | Layer | Read |
|---|---|---|
| Tuscaloosa, AL | City of Tuscaloosa, `Tuscaloosa_Administrative_Areas/FeatureServer/0` (the layer behind the city's "City Council Look-Up" app) | 7 districts, 2026-12-17 |

## Data

- `stg_law_area_boundary` carries each feature's own fields (`properties`).
- Mart `council_district` (published to `public`), one row per district. PK `council_district_id`
  (`<jurisdiction_id>:<district number>`), FK `jurisdiction_id` to `jurisdictions`. Columns: `district_number`,
  `district_label`, `is_vacant`, `member_name`, `person_id`, `contact_email`, `contact_phone`, `district_url`,
  `polling_place`, `polling_note`, `geometry` (GeoJSON, simplified to about 5 m), `source_map_url`, `read_at`.
- Cities name their fields differently. The mart reads the names cities use: district from `district_id`, `district`
  or `ward`; member from `rep_name`, `council_member`, `councilmember`, `representative` or `member_name`; contact from
  `district_email`/`email` and `district_phone`/`phone`; the city's page from `url`/`website`; polling place from
  `polling_station` and `polling_notes`. A new city whose layer uses other names needs them added there.
- A seat the layer lists as vacant (or names no one) has no member. The member is matched to our roster
  (`body_membership`, the place's main body, current seats) by name, ignoring punctuation and Sr./Jr.; no match leaves
  `person_id` null, never a guess.

## API

`GET /api/jurisdictions/{id}/council-districts` (`api/routes/council_districts.py`): `available`, `districts[]` with the
columns above, `source_map_url`, `read_at`. A place whose map we don't hold answers `available: false`, and the page says
"We don’t have `<place>`’s council district map yet. Some places elect their whole council citywide and have no districts."

## Adding the next city

1. Find candidate council or ward district layers on ArcGIS Online with the read-only discovery CLI (#4405):

   ```bash
   python -m ingestion.law_areas.find_council_layers --state AL --limit 10
   ```

   It prints each polygon Feature Service's URL, publisher/owner signal (`OWNER_OK`), feature count, detected
   district/member/contact fields, and whether the city is already seeded. It never edits the seed automatically.
2. Check it is the government's own layer, and that its district count matches the council.
3. Add a seed row (`boundary_kind = council_district`, `name_field`, `publisher`, `map_url` for people), run the loader
   for that layer, then `dbt build --select law_area_boundary_layer stg_law_area_boundary council_district` (through
   `python -m hosting.dbt_guard`).
4. If its field names differ from the ones listed above, add them to `council_district.sql`.

State house, state senate and US House districts for any location come from the Census Bureau and are #4404.

State senate, state house and U.S. House districts, for any place: [State and U.S. House districts](legislative-districts.md) (#4404).

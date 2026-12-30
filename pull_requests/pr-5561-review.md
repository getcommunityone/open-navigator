---
pr: 5561
branch: feat/5560-home-address-tracts
title: "fix(privacy): keep a home's census block group and tract, not its address"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 37962483e659df93a02108ac0b62f2cd22a45c21
verdict: approve-with-nits
---

# PR Review: fix(privacy): keep a home's census block group and tract, not its address

## Summary

This replaces the automatic text scan, which found nothing. The first version could lose addresses for good and left
half of each decision's address in place. Both are fixed on this branch, with tests. The reviewer also wrote the fixes,
so a second read of `dbt_project/macros/mask_home_places.sql` is worth having.

**Hold for the owner.** Merging changes no stored row by itself. The first `event_place` build or
`mask_home_addresses` run after it blanks 12,592 rows and takes most decision pins off the map:

| Served from | Now | Goes when homes are masked | Left |
| --- | --- | --- | --- |
| `public.event_place_geocoded` (decisions map, near home, alerts) | 4,028 points | 3,133 | 895 |
| `decision_place_label` (reel map, policy questions), at its next build | 1,724 labels | 933 (705 with a point) | 791 |

## Scope of Change

dbt: the home rule (`stg_places__home_address`), the masking macros, post-hooks on `event_place` and `event_decision`,
block group columns on `event_place_geocoded` and `meeting_place_tract`. Python: `ingestion.geocode.home_tracts`, the
nightly meeting-places job and the #5463 read. Docs: `web_docs/docs/development/meeting-mentions.md`.

## CI Status

Not run on these commits yet: they haven't been pushed. Results of the local runs are under Test Coverage.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Fabricated data: none; test addresses are made up.
- Personal data: this PR removes home addresses from served tables. What still shows one is listed under Follow-up.
- Destructive data changes: yes, on purpose. Every blanked row is copied to `bronze.place_home_address` first.

## Strengths

- Nothing is removed from `bronze`, as the owner asked on 2026-12-29.
- The tract lookup sends one Census batch at a time, logs only counts and writes no address or point.

## Findings

### 🔴 Blocking (Critical): all fixed

1. **A build could lose addresses.** The `event_place` post-hook blanked home rows without a copy; only the hand-run
   macro made one. No stored home row shares an id with a `bronze` row. Now `mask_home_places()` copies and blanks in one
   statement, keyed on (`event_place_id`, `extracted_at`), and creates the table itself. If a row can't be copied, the
   build fails and changes nothing. A second run finds nothing to do.
2. **Half of each decision stayed unmasked.** `mask_home_decision_refs` updated the same row twice in one statement, and
   Postgres keeps only one. Reproduced on the old code: after one run, all 4 test decisions kept the address slug in
   `place_refs`. The old test ran the mask twice, which hid it. Now it is one update, tested with one run.

### 🟡 Should fix (Important): all fixed

1. **Things that aren't homes were blanked:** numbered streets ("10th Avenue"), blocks, county roads, corridors,
   junctions and named buildings. 2,665 of the 25,515 rows the old rule called homes no longer are.
2. **Homes were kept because of the city's name** ("Asbury Park" holds "Park"). 122 rows are now homes.
3. **Lettered house numbers** ("W123N4567") weren't seen as addresses. 133 more rows are now homes.
4. **Only churches counted as places of worship.** Mosques, synagogues, temples and others now count the same way.
   The first try at this missed "place of worship" itself; a test caught it and it is fixed.
5. **Masked ids could be guessed** by hashing known addresses. They are now random and kept in the copy.
6. **A row blanked before its tract lookup was never looked up.** The lookup now reads the copy too, and a missing homes
   view no longer stops the nightly job.

### 🔵 Nits / suggestions (Minor)

- `event_place_id` is still a plain hash of the old key. Blanked rows have no point, so the public view leaves them out.
- "Suite" isn't a business word, so an office suite with no other clue is treated as a home.
- A street name with a business word and no "Street" or "Road" after it can still keep a home.
- The PR description still says to run the macro before any build. That is no longer needed for safety.

## Question for the owner

The written rule keeps an address when its decision's text names a business or public place, even if the address belongs
to someone who only spoke about it. In a sample of 40 kept addresses, 5 were clearly such speakers. **Should the text
count only when the decision is about that address?** Yes would mask about 650 more rows (at most 659),
where the text doesn't give the house number and the address isn't the decision's main place. Some are real sites.

## Sample of the rule (read-only, 2026-12-29)

23,105 of 25,160 numbered rows are homes: 12,592 stored and 10,513 `bronze` readings.

| 40 random rows | Clearly wrong | Can't tell |
| --- | --- | --- |
| Called homes | 3 (a company's site, a shop, a place of worship's site) | most: the text gives only an address |
| Called not homes | 5 (speakers' addresses) | about 4 |

The sample was read just before places of worship were widened, which moved 14 rows.

## Follow-up: what still shows an address (one new issue)

Counts cover every numbered address, not only homes.

| Where | Count | Read by |
| --- | --- | --- |
| `event_decision` headline or statement | 1,677 of 12,840 decisions; about 1,170 also point to a place that gets masked | decision pages, near home |
| `meeting_decision_item` | 318 locations and 512 titles, of 5,249 items; none of the 318 has a pin | `api/routes/place_decisions.py` |
| `decision_clip` headline | 133 of 2,325 clips | `api/routes/reels.py` |
| Decision place ids with no place row | 7 decisions | `api/routes/decisions.py` |
| Decision place ids the rule doesn't list | 112 decisions, mostly blocks and highways | `api/routes/decisions.py` |

Not served: `int_addresses__unioned` (2,418 homes by the first version's rule, until it is rebuilt) and the old backup
`gold.event_decision_bad_2691`. Also for that issue: the block backfill in `backfill_places.py` logs the cache key when a
lookup fails, and the key can be an old home address.

## Repo-Rule Compliance

| Rule | Status |
| --- | --- |
| Issue first, docs with the change | Yes: #5560, `meeting-mentions.md` |
| `bronze` keeps source records whole | Yes |
| Every faith treated alike | Yes, after the fix |
| Data removal waits for the owner | Yes: hold until the owner agrees to the map change |
| Contracts | `meeting_place_tract` regenerated; `event_place_geocoded` lists no columns, so nothing changes there |

## Test Coverage

All on throwaway Postgres clusters or without a database, never on the warehouse. 209 tests pass:

- 36 home tests (`packages/ingestion/tests/test_home_address_tracts_5560.py`): the rule's cases, one run masks both
  decision columns, a failed copy blanks nothing and fails the build, a second run loses nothing, the undo restores
  `event_place` and `event_decision` exactly, ids are random and stable, lookup from the copy.
- 103 for the #5463 meeting read and its nightly job, contracts, geocoding and protected tables. 5 tests in those files
  didn't match the name filter and weren't run.
- 70 for the pages that read these places: near home, reels, place pins, alerts.

The 103 and 70 ran one commit before the last, which changed only the place-of-worship wording and its test. The home
tests ran on the last commit's code. `ruff check` passes on the two Python files changed in review. dbt compiles all the
changed models. The full suites are left to GitHub.

## Owner steps after the merge

Run from `~/projects/open-navigator`, on an up-to-date `main`. Steps 1, 3 and 4 change only this machine's database.
Step 2 sends the 255 addresses to the US Census Bureau's geocoder, as the PR's lookup already does for the others.
Don't skip step 1: until it runs, the database holds the first version's rule, which would blank 13,881 rows.

```bash
cd ~/projects/open-navigator && git pull && set -a && . ./.env && set +a
# 1. the new home rule and the views that use it
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard -- run --select stg_places__home_address stg_places__address event_place_geocoded)
# 2. block groups for homes not looked up yet (255 rows; Census, free)
.venv/bin/python -m ingestion.geocode.home_tracts --database-url "$NEON_DATABASE_URL_DEV"
# 3. copy, then blank (refuses while step 2 is unfinished)
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard -- run-operation mask_home_addresses)
# 4. the tables that repeat place ids and labels
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard -- run --select event_decision_place decision_place_label)
```

`NEON_DATABASE_URL_DEV` is this machine's own database (`localhost:5433`), despite its name.

| Table | Change on 2026-12-29 data |
| --- | --- |
| `bronze.place_home_address` | new, 12,592 rows |
| `gold.event_place` | 12,592 rows blanked, none deleted; 8,574 of them already have a block group |
| `gold.event_decision` | 1,896 decisions get new place ids |
| `gold.event_decision_place` | 2,957 of 24,669 links get new place ids |
| `gold.decision_place_label` | 933 of 1,724 rows go |

## Undo

1. Revert the PR and pull. Otherwise the next `event_place` build blanks the rows again.
2. Run the SQL below in one transaction. Decisions go first, because they need the masked ids. `event_place` and
   `event_decision` come back exactly as they were; a test runs these two statements.
3. Rebuild what reads them:
   `run --select stg_places__address event_place_geocoded event_decision_place decision_place_label`, through
   `hosting.dbt_guard` as in step 4 above.

Keep `bronze.place_home_address`: it is the only copy of the blanked rows.

```sql
BEGIN;
WITH s AS (SELECT DISTINCT analysis_id, home_id, place_id FROM bronze.place_home_address)
UPDATE gold.event_decision d SET
  primary_place_id = coalesce((SELECT s.place_id FROM s WHERE s.analysis_id = d.analysis_id AND s.home_id = d.primary_place_id),
                              d.primary_place_id),
  place_refs = coalesce((SELECT jsonb_agg(coalesce(s.place_id, r.ref) ORDER BY r.ord)
                         FROM jsonb_array_elements_text(CASE WHEN jsonb_typeof(d.place_refs) = 'array' THEN d.place_refs END)
                              WITH ORDINALITY AS r(ref, ord)
                         LEFT JOIN s ON s.analysis_id = d.analysis_id AND s.home_id = r.ref), d.place_refs)
WHERE d.primary_place_id ~ '^home_[0-9a-f]{12}$' OR d.place_refs::text ~ '"home_[0-9a-f]{12}"';
UPDATE gold.event_place p SET
  place_id = s.place_id, extraction_key = s.extraction_key, raw_text = s.raw_text,
  normalized_address = s.normalized_address, street_address = s.street_address, geocode_query = s.geocode_query,
  latitude = s.latitude, longitude = s.longitude
FROM bronze.place_home_address s
WHERE s.event_place_id = p.event_place_id AND s.extracted_at = p.extracted_at AND p.place_id = s.home_id;
COMMIT;
```

## Verdict

**approve-with-nits**, held for the owner: merge once CI is green and the owner agrees to the map change above.

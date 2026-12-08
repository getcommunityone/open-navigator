---
pr: 2244
branch: feat/2235-flock-local-groups
title: "feat(stories): local groups organizing against Flock cameras on the license-plate story"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: general-purpose subagent (Sonnet, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(stories): local groups organizing against Flock cameras on the license-plate story

## Summary
The PR parses a browser-saved copy of DeFlock's groups page into bronze, then builds `stg_deflock__group` and the served `alpr_local_group` mart. It adds `GET /api/topics/{topic}/local-groups` and a "Local groups organizing against Flock cameras" screen on the license-plate-readers story.

Nothing is fetched from DeFlock: its data host's robots.txt says `Disallow: /`. The reviewer found no Critical issues and three Important ones; all three are fixed on the branch. The coordinator also caught two data bugs and fixed them: a duplicate group name dropping a real group, and "Polk" matching the wrong place. Verdict: approve-with-nits.

## Scope of Change
- Files changed: about 26 (excluding the review file)
- Areas touched: packages (ingestion), dbt_project, api, web_app, web_docs, tests
- Commits:
  - fcfc37c0 feat(stories): local groups organizing against Flock cameras on the license-plate story (#2235)
  - f30db1a5 fix(deflock): two groups with one name in a state both survive; the link joins the key (#2235)
  - 5000a318 merge of origin/main
  - 16a5cf76 fix(stories): local groups match whole place names, prefer the larger place, keep web links only (#2235)
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass (previous head; re-running on the review-fix commit) |
| Documentation Build | pass (previous head) |
| Backend Tests | pass (previous head) |
| API Types | pass (previous head) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The pre-commit hooks passed.
- **Fabricated data:** clean. Served code shows only parsed values. The test fixtures use "Example" names and `example.org` links, and live only in tests.
- **Personal data / privacy:** clean. Only a group's name, area and link are stored. No organizer is named. The loader makes no network call. DeFlock is credited in the API, the UI and the docs.
- **Destructive data changes:** clean. The load is an idempotent upsert per saved-file hash, with no deletes.

## Strengths
- The source review is written down. `deflock.org` allows crawling (`use=reference`), `cms.deflock.me` disallows it, so the owner saves the page and the loader parses the file.
- The scope label comes from the API's `scope`, and a city that falls back to its state says so.
- Mart matching was checked against the real `gold.jurisdictions` table. The compiled model ran read-only on 11 sample groups from the owner's list, and every match was correct.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
1. **Fixed.** `api/routes/topic_local_groups.py`: the area match was a substring (`position(...)`), so "Eden" matched "Hidden". It now compares the city to whole names from the area's list, split on `,` `;` `/` `&` and "and". This was verified in Postgres: Wilmington, Tempe, QC and College Station match; Eden does not. Hyphenated areas ("Dallas-Fort Worth") don't split, by design, so as not to break names like Winston-Salem. They fall back to the state's list.
2. **Partly fixed.** The SQL isn't covered by the mocked API tests. As a stand-in, the mart's matching ran on real jurisdictions, and the API's match expressions ran in Postgres, as above. A DB-backed API test is left as a gap.
3. **Fixed.** The contract was only partly met:
   - `state_jurisdiction_id` (the state FK) is added.
   - The route change (`/api/topics/{topic}/local-groups`) and the extra fields are recorded on #2235 in a dated comment.

### Coordinator findings (fixed)
- **Duplicate group names:** DeFlock lists "DeFlock CT" twice under Connecticut. A name|state key dropped the second one and would have collided on the mart PK. The key is now name|state|link in bronze and in `group_id`. Tested.
- **Wrong place for "Polk":** "Polk" (Florida) matched the town of Polk City, because the city-key macro drops the "City" suffix. The rule is now:
  1. a city named exactly as the area;
  2. otherwise, the more populous of a suffix-only city match and a county of that name.
  "Polk" now gives Polk County, and "Boise" gives Boise City. Verified by the probe.

### 🔵 Nits / suggestions (Minor)
1. **Fixed.** The `LIKE lower($2) || ' %'` pattern is replaced by a `left()` comparison, so `%` and `_` in a city name are plain text.
2. **Fixed.** Only `http(s)` links are kept: a `javascript:` or `data:` href is dropped. Tested.
3. **Fixed.** Skipped list items (no name, or no state heading) are logged as a count.
4. **Fixed.** The empty-state text names the place the answer covers, so it agrees with the scope label. Tested.
5. **Fixed.** A test now covers a group with no link that sits next to a linked one.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2235 has all four parts; branch `feat/2235-flock-local-groups`; `Closes #2235`; follow-up #2237 |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `ingestion.deflock.groups` CLI |
| dbt for transformations | Yes | Typing and matching happen in dbt; Python only parses the saved page |
| Naming | Yes | `state_code` + `state`, `website_url`, no `dim_`/`fact_` |
| Keys | Yes | PK `group_id`; FKs `jurisdiction_id` and `state_jurisdiction_id`; ODCS regenerated |
| Scope label matches filter | Yes | Label from the API's `scope`; fallback note; empty text agrees |
| Docs | Yes | `development/deflock-local-groups.md`, `citations.md` |
| Telemetry and logging | Yes | `topic-local-groups` span; loguru in the loader |
| Tests | Yes | Parser, API and frontend utils |

## Test Coverage
Run locally:
- `pytest` on the groups loader, local-groups API and `packages/datamodels/tests` (ODCS and ODPS): 56 passed.
- `vitest` on topicLocalGroups and topicStoryScreens: 15 passed.
- `tsc --noEmit`: clean. `ruff check`: clean.
- `dbt parse` and `dbt compile --select alpr_local_group`: OK.
- The compiled mart ran read-only on 11 sample groups against `gold.jurisdictions`.

Not run: the loader on the real saved page (the owner hasn't saved it yet) and `dbt build`, since bronze is empty.

## Verdict
**approve-with-nits.** Merge once the required checks are green on the latest commit. After merge, load the saved page: `--dry-run` first, expecting about 130 groups.

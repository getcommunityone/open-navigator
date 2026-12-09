---
title: Google website lookup
description: How the owner finds official websites for governments that have none, using Google AI Mode by hand, and how each pasted answer is checked.
---

# Google website lookup

About 21,871 counties, cities and towns have no official website after the dbt matching in
[Jurisdiction website matching](jurisdiction-website-matching.md). The owner asks Google AI Mode for them by hand, in
batches, and pastes the answers into the admin screen **`/admin/website-lookup`** (Admin, then "Website lookup").
The tool never fetches Google. It only builds the links, stores the pastes and checks the websites the owner pasted.

## Workflow

1. **Batches.** `python -m ingestion.website_lookup.cli --build-batches` selects governments from
   `public.jurisdictions` with `is_government` and no `website_url` (types county, city, town), ordered counties first,
   then cities by population, then towns by population. Each batch grows until its encoded Google link would pass 1,900
   characters. Batches are stored once and numbered from 1. Running the flag again only appends batches for places in
   no batch yet; existing numbers never change.
2. **Open and paste.** The screen shows one batch: an **Open in Google** link, a paste box, and Submit, Skip,
   Previous, Next, Next to do and jump-to-batch, with progress (done, skipped, to do).
3. **Submit.** The raw paste is stored as it came. Lines shaped `id,website` are parsed (prose and code fences are
   ignored). Ids that are not in the batch are stored as `rejected:unknown_id`. The latest answer per place wins, so a
   batch can be re-opened and re-submitted.
4. **Checks** run in the background, one request at a time, at least 1 second apart, identifying as `open-navigator`.
   The page shows "checking…" and refreshes. **Re-check unreachable** retries only the unreachable ones.

A first paste can be loaded from a file:
`python -m ingestion.website_lookup.cli --import-paste FILE --batch N`, then `--check N`.

## Checks and statuses

| Status | Meaning |
|---|---|
| `verified` | The site answers and its page text (first 200 KB, case and accents folded) names the place |
| `blank` | Google left the website empty |
| `unreachable` | Connection error or timeout (15 s) |
| `blocked:bot_check` | The site served a bot check or challenge page ("One moment, please…"). It is never verified, and the tool doesn't try to get past it; look at it yourself |
| `rejected:shared_host` | The same host (without `www.`) went to more than one place, e.g. `nyc.gov` for three counties |
| `rejected:directory` | A portal or directory such as the `pr.gov` portal itself (its municipio subdomains, like `lares.pr.gov`, are checked normally), `okcounties.org`, Wikipedia or Facebook |
| `rejected:http_<code>` | The site answered with an error status |
| `rejected:name_missing` | It answered, but the place name (without "town", "township", "municipio", "county", "city") is not in the page |
| `rejected:unknown_id` | The id is not in this batch |

## Tables

Created by the tool if missing (never dropped or emptied): `bronze.bronze_website_lookup_batch`,
`bronze.bronze_website_lookup_paste` (raw text per submission) and `bronze.bronze_website_lookup_answer` (one row per
place per submission, with `check_status`, `http_status`, `final_url`). A later dbt step reads only `verified` rows as
`website_source = 'owner_lookup'`, ranked last.

Code: `packages/ingestion/src/ingestion/website_lookup/`, API: `api/routes/website_lookup.py`
(`/api/admin/website-lookup`, admin only). Tracked in #2766.

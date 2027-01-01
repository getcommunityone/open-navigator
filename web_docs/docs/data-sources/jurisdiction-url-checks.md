---
title: "Jurisdiction website URL checks"
description: "How open-navigator checks each jurisdiction's known website URLs, what the history table keeps, and how the checker stays polite."
tags: [data-sources, jurisdictions, scraping]
---

# Jurisdiction website URL checks

Places move sites (to `.gov` domains, to new vendors) and links break. The checker
visits every known URL for a jurisdiction and keeps one row per check, so a change
or a breakage shows up over time. Tracked in #2537.

## Run it

```bash
python -m ingestion.jurisdiction_urls.check --states AL --limit 200
python -m ingestion.jurisdiction_urls.check --dry-run            # check, write nothing
python -m ingestion.jurisdiction_urls.check --resume 30          # skip URLs checked in the last 30 days
python -m ingestion.jurisdiction_urls.check --read-page --resume 30 --hosts 16 --titles titles.csv
```

**`--read-page` finds sites somebody else took over.** A lapsed town address can be bought, and one we linked to had become
a gambling page (#5976). This opens the website each place shows when it worked last time and isn't on a `.gov`, `.mil` or
state `.us` name, which can't be bought. A site we have never checked is opened too, government names included, and the
largest places come first. It looks for these in the title and description. A gambling, adult,
pharmacy or for-sale page is recorded with `error = 'taken_over: <why>'`, so it counts as a failed check and the address is
dropped at the next build. About 5,500 sites take half an hour with `--hosts 16`.

**It also asks the page for proof of whose it is.** No list of bad words catches everything: one town's old address now
sells fish dryers. When the page's title, description or visible text holds the place's name, as words, and a word for its
government (mayor, city council, clerk, school district), the check is saved with `source = 'page_named'`. A title that
names a chamber, a visitor site, a development group or a "guide" doesn't count, whatever the page says. Any other page
keeps `source = 'page_read'`. That isn't a failed check, because a bot check or a page drawn by a script can still be the
right site, so our own site keeps the link. The open data takes only `page_named`. The page's text is read and not kept.
An address that timed out or dropped the connection is tried again on the next run.

**`--read-page --home-line` gives a refused site one more try.** Many governments refuse an address that belongs to a VPN. Each
site that answered 403 or dropped the connection gets one request over the home line, still as `open-navigator`. One that
fails there too is saved with `source = 'home_line'` and isn't tried again for 30 days. It won't start when no VPN is up.

**archive.org is the last place to look.** `python -m ingestion.jurisdiction_urls.archive_copy` reads the Internet Archive's newest
copy of each site that refused or dropped every visit, one at a time, largest places first. A copy from the last six months
that names the place is saved with `source = 'archive_named'`, and any other answer with `archive_read`. Both carry
`error = 'archive_copy: <date>'`, so neither counts as a site that worked.

`--titles` saves each title, with the answer in `names_its_place`, so a person can look for pages that name another place.

Code: `packages/ingestion/src/ingestion/jurisdiction_urls/check.py`.

## Where the candidate URLs come from

Read-only SELECTs on the warehouse, de-duplicated per (`jurisdiction_id`, URL):

| `source` value | Table |
| --- | --- |
| `jurisdictions` | `public.jurisdictions.website_url` |
| `gsa`, `league`, `naco`, `nces_directory`, `uscm`, `wikidata`, `override` | `intermediate.int_jurisdiction_websites` (its `website_source`) |
| `page_read`, `page_named` | `public.jurisdictions.website_url`, read by `--read-page`; `page_named` when the page names the place |
| `tml` | `bronze.bronze_tml_city.website_url` (#2520) |
| `civicpatch` | `bronze.bronze_officials_civicpatch_organization.jurisdiction_website` (#2480) |

TML and CivicPatch rows carry no warehouse `jurisdiction_id`, so they are matched on
normalised name plus state code; ambiguous or unmatched rows are skipped.

## The history table

`bronze.bronze_jurisdiction_url_check` is append-only (never updated, dropped or
truncated). One row per (`jurisdiction_id`, `url`, `checked_at`) (the primary key):

| Column | Type | Meaning |
| --- | --- | --- |
| `jurisdiction_id` | text | The jurisdiction the URL belongs to |
| `url` | text | The URL as checked |
| `checked_at` | timestamptz | When the check ran |
| `status_code` | integer | Final HTTP status; null when no response |
| `final_url` | text | URL after redirects (a differing value means the site moved) |
| `error` | text | `timeout`, a network error, `robots` (disallowed, not fetched), `host_blocked`, or `taken_over: <why>` |
| `source` | text | Which candidate source supplied the URL |

## Politeness

Follows AGENTS.md, "Scraping".

- Identifies as `open-navigator/1.0 (civic data; +https://www.communityone.com)`.
- Fetches and honours each host's `robots.txt` (cached per host); a disallowed URL is recorded with `error = 'robots'` and not fetched.
  A government's own site (`.gov`, `.mil`, or a state's `.us` name) is public record, so a Disallow rule doesn't stop us there; we still wait its Crawl-delay.
- HEAD first, GET when HEAD returns 403, 405, 501 or a 5xx; follows redirects; 15 second timeout.
- At most one request in flight per host and at least 2 seconds between requests to the same host. Different hosts run concurrently (8 at a time, or up to 16 with `--hosts`).
- A 403 or 429 from a host is recorded and the checker makes no further requests to that host in the run (the rest are recorded as `host_blocked`).

## In dbt

- `staging.stg_jurisdiction_url_check` (view): the history, typed, one row per (`jurisdiction_id`, `url`,
  `checked_at`). `is_checked` is false for `robots` and `host_blocked` rows, which were never fetched. `is_working` is
  a 2xx or 3xx final status with no error. Until the first check run creates the bronze table, it reads an empty,
  typed stand-in, so a build doesn't fail.
- `intermediate.int_jurisdiction_website_check_latest`: one row per jurisdiction with at least one real check (PK
  `jurisdiction_id`). Columns: `website_checked_at`, `website_status` (the latest check's status, null on a timeout),
  `checked_url`, and `latest_working_url` / `latest_working_at` (the final URL of the most recent working check, null
  when none worked).

## Follow-up (not built yet)

Wiring into the public mart: `jurisdictions.website_checked_at` (timestamptz) and `website_status` (integer) from
`int_jurisdiction_website_check_latest`, with `website_url` serving `latest_working_url` when the current URL's
latest check failed.

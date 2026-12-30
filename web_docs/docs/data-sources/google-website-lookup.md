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
2. **Open and paste (#3225).** The screen shows one batch, with Previous, Next, Next to do, jump-to-batch and progress
   (done, skipped, to do) at the top, then three numbered steps (#2797): **1. Look up these places** (the **Open in
   Google** link and the batch's places by name), **2. Paste Google's answer** and **3. Check each website**. A **How
   this works ↗** link opens this page. Google stays a person's step. Everything after it is one click each:
   press **g** (or click Open in Google), copy Google's answer, then press **v** (or click **Paste and submit**). The
   button reads the clipboard on the click and submits it for the current batch. If the browser won't let the page read
   the clipboard, or it is empty, the paste box takes focus and says "Press Ctrl+V here, then Submit"; the box and
   **Submit** still work. The keys are ignored while you type in a field or hold Ctrl, Alt, Shift or Cmd.
3. **Submit.** After a submit the page moves straight to the next batch that still needs a lookup and says the earlier
   batch's sites are being checked, so you never wait for the check. The raw paste is stored as it came. Lines shaped `id,website` are parsed (prose and code fences are
   ignored). Ids that are not in the batch are stored as `rejected:unknown_id`. The latest answer per place wins, so a
   batch can be re-opened and re-submitted.
4. **Checks** run in the background, identifying as `open-navigator`. Up to 8 sites are checked at once, but each site
   gets one request at a time, at least 1 second apart (#3226). The page shows "checking…" and refreshes. Passed sites
   can be judged by hand with **Official** and **Not official**, or later from a Claude chat (`lookup_review_queue`,
   `lookup_record_reviews`; see below). **Re-check unreachable** retries only the unreachable ones.

A first paste can be loaded from a file:
`python -m ingestion.website_lookup.cli --import-paste FILE --batch N`, then `--check N`.

## From a chat (MCP, #2798)

The same workflow runs from a Claude chat, so the owner only clicks a link and pastes. Add the local admin MCP server
once, from the repository root:

```bash
claude mcp add website-lookup -- .venv/bin/python -m navigator_mcp.lookup_admin
```

Then say "next website batch" in a Claude Code session. The loop:

1. `lookup_next_batch`: Claude shows the batch number, its places and the **Google AI Mode link**.
2. You open the link, copy Google's whole answer and paste it into the chat.
3. `lookup_submit_answer`: Claude stores the paste and runs the same checks as the page, up to 8 sites at once rather than one by one, for a
   batch. It reports each place: verified, blank, unreachable, bot check, or rejected with the reason.
4. `lookup_review_queue` and `lookup_record_reviews`: Claude reviews the sites that passed, marking each official,
   not official or unsure with a reason.
5. Claude sums up and offers the next batch. `lookup_batch` reopens a batch by number, and `lookup_batch_report`
   shows a batch's results again.

The server is stdio only and runs on the owner's machine. It writes the local warehouse (`OPEN_NAVIGATOR_DATABASE_URL`
from `.env`) and isn't part of the public, read-only CommunityOne Navigator MCP server. No tool fetches Google, because its
terms forbid automated searching: only you open the link. An owner's verdict on the page is never overwritten.
Code: `ingestion.website_lookup.assistant` (logic, tested) and `navigator_mcp.lookup_admin` (the MCP wrapper).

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

## Review

A check can't tell an official site from a tourism, campaign or news site that names the place, so each
`verified` answer is reviewed (#2778). The owner collects the answers from Google; Claude reviews them in a Claude Code
session, with no API calls; the owner can overrule on the page.

- The check stores the final URL, the page title (200 characters) and a visible-text excerpt (about 600 characters).
- `python -m ingestion.website_lookup.cli --review-queue [--limit N]` prints JSONL (stdout only) of the latest answer
  per place that passed the checks and has no review: `jurisdiction_id`, `name`, `state_code`, `jurisdiction_type`,
  `website_url`, `final_url`, `page_title`, `page_excerpt`.
- `python -m ingestion.website_lookup.cli --apply-review FILE` reads JSONL `{jurisdiction_id, verdict, reason}` with
  `verdict` one of `official`, `not_official`, `unsure`, and records it on the place's latest answer
  (`review_verdict`, `review_reason`, `reviewed_by = 'claude'`, `reviewed_at`). A row the owner reviewed is never
  overwritten. It prints the counts applied, skipped for the owner, without an answer, and invalid lines.
- On `/admin/website-lookup` the Review column shows the verdict, reason and who reviewed, with **Official** and
  **Not official** buttons on rows that passed the checks. The owner's click sets `reviewed_by = 'owner'` and wins over
  Claude's verdict (`POST /api/admin/website-lookup/answers/{answer_id}/review`).
- Only `review_verdict = 'official'` feeds the website match (#2770); `verified` alone no longer does.

## Meeting lookup

The same paste-from-Google loop finds the meetings worth reading for each state and question. See
[Meeting lookup from a Google paste](../development/meeting-lookup-paste.md) (#3422).

## Save a page: directory pages our crawler can't read (#2767)

Some public directory pages refuse automated requests: a bot check ("One moment, please..." on boroughs.org and
michigantownships.org), a 403, dropped connections, or a cached record of `error`. We never get past a bot check by
automated means (AGENTS.md, "Scraping"). The allowed path is a person opening the public page in their own browser and
saving it. The save-a-page queue keeps track of which pages need that, and what each save yielded.

### Built so far (first slice)

`scrapers.state_directories.save_page_queue` (`packages/scrapers/src/scrapers/state_directories/save_page_queue.py`):

- **Tasks** come from the state-directory crawl cache (`data/cache/state_directories/<ST>/index.jsonl`): one task per
  page whose latest record is `error`, `robots` or `blocked`. A page saved or fetched later (status 200) drops out.
- **Submit** takes the page's HTML as pasted (view-source, select all, copy). An empty page, one over 5 million
  characters, or a page that is itself a bot check is refused and nothing is written. Otherwise the page is filed
  through `import_saved.import_html` as the cached copy of its original URL, with the time it was saved, and the task
  records the cache file and how many links the page has. `python -m ingestion.state_directories.links` then loads
  its links like any crawled page.
- **Moves:** a task to do can be skipped, a skipped task can go back to the queue or be submitted, and a done task is
  final.
- **Table** `bronze.bronze_saved_page_task`, one row per URL: `task_id` (bigserial, primary key), `url` (unique),
  `state_code`, `kind` (`state_directory` or `league`), `reason`, `status` (`todo`, `done` or `skipped`),
  `saved_path`, `links_found`, `created_at`, `submitted_at`. The pasted HTML is kept in the cache file, not the table.
  The store creates the table if it is missing and never drops or deletes. Building again adds only new URLs; a URL
  already queued keeps its status.

```bash
python -m scrapers.state_directories.save_page_queue build      # add tasks from the cache (--state PA to limit)
python -m scrapers.state_directories.save_page_queue progress   # done / skipped / to do
```

Tests: `packages/scrapers/tests/test_save_page_queue.py` (no network) and `tests/db/test_saved_page_task_db_2767.py`
(a throwaway Postgres). "One moment, please" is now one of the crawler's bot-check markers.

### On the page (second slice)

On `/admin/website-lookup`, **Save a page →** opens the queue in place of the Google batches; **← Google batches**
goes back. It shows one task at a time:

- the page link (opens in your own browser), its state, why the crawler couldn't read it, and what to look for;
- a paste box for the page's HTML (view-source, select all, copy) or its text, with **Submit** and **Skip** (a skipped
  task shows **Back to the queue** instead), and **Previous** and **Next to do**;
- progress: done, skipped and to do, out of the total;
- after a save, how many links the page had, with a link to the source page. A pasted bot-check page or an empty paste
  is refused with the reason, and nothing is saved.

The page reads and writes the queue through `/api/admin/website-lookup/save-page/...` (`api/routes/save_page_queue.py`;
`next?after=`, `tasks/{id}`, `tasks/{id}/previous`, and POST `submit`, `skip`, `reopen`). Nothing there fetches a page,
and the pasted page goes only to the cache file, never to the table or the log. The batch keys (g, v) don't act while
the queue is open. Tests: `tests/test_api_save_page_queue_2767.py` and
`web_app/src/components/websiteLookup/SavePageQueue.test.tsx`.

### League directory pages (third slice, 2026-12-16)

`build` now also adds a `league` task for each league-of-cities directory page that refused us, from the last run of
`scrapers.leagueofcities.download_league_city_directories` (`data/cache/leagueofcities/<ST>/`):

- the league homepage, when `cities.json` records `homepage_http_<status>` (reason "league homepage: http 403");
- every page `pages_index.json` marks `fetch_failed` (reason "league page: http 429", or "no response" for a dropped
  connection).

A saved league page is filed as `leagueofcities/<ST>/saved_pages/<url key>.html`, with a line in
`saved_pages/index.jsonl` (`url`, `status` 200, `fetched_at`, `file`, `source: saved_by_owner`); nothing goes to the
state-directory cache. A URL already saved there drops out of the next build. A bot-check paste is refused, as for
state directories. `build --kind league` (or `state_directory`) builds one kind only; the default builds both.
Tests: `packages/scrapers/tests/test_save_page_queue_league_2767.py`.

### The league downloader reads saved pages (fourth slice, 2026-12-16)

`download_league_city_directories` reads a page from `leagueofcities/<ST>/saved_pages/` when a person saved that URL,
and fetches it only when nobody did, so a saved homepage or directory page fills that state's directory on the next
run. A saved page is read with status 200 and no request or pause. Links on it are still followed over the network
under the usual rules, and a page that refuses us becomes a new task. The index's last line for a URL wins, and a line
whose file is missing is ignored. (California's `my.calcities.org` grid has its own reader and doesn't use saved pages.)
Tests: `packages/scrapers/tests/test_league_reads_saved_pages_2767.py`.

### The places a saved page names (fifth slice, 2026-12-17)

After a save, the queue shows the places the page's links name, under the link count: "Its links name 12 places in
PA:", then each place's name, linked to the website the page gives for it. If no link matches, it says "Its links name
no city, town or county in PA we could match."

- **The match:** `ingestion.state_directories.saved_page_matches.match_places`, the Python mirror of
  `int_state_directory_jurisdiction_url.sql`. It takes the page's off-site links and drops social media, document files
  and anchors shorter than 3 or longer than 60 characters. It then matches the normalized anchor
  (`names.normalize_name`) to a city, town or county of the task's state, read from `jurisdictions`, honouring the
  kind word (county, city, township). A link counts only when it is unambiguous: exactly one city or county, or with
  none, exactly one town. The portal-host rule needs the whole state, so the warehouse match applies it on the next
  `ingestion.state_directories.links` load and dbt build. That match stays the authority.
- **The API:** `POST .../save-page/tasks/{id}/submit` returns `matched_places: [{jurisdiction_id, name, link_url}]`.
  It is null on every other answer, and when the match can't run (no state, or no `jurisdictions`). A failed match
  never undoes the save.
- **Decision (cloud worker 2, 2026-12-17):** the places are worked out for the answer to the save and not stored, so
  `bronze_saved_page_task` keeps its contract. A later look at the task shows the link count alone.
- **Tests:** `packages/ingestion/tests/test_state_directories_saved_page_matches_2767.py`,
  `tests/test_api_save_page_queue_2767.py` and `SavePageQueue.test.tsx`.

### Government websites that turned us away (sixth slice, #5754, 2026-12-30)

A city, town or county joins the queue by itself when its own website refused the site survey (which already tries the
home line once) and we hold no meetings for it. The largest places come first. On 2026-12-30 that was 2,219 places, and
for 1,239 of them we also hold another address. School districts are not queued yet (1,941 were blocked).

For each one a person does one of two things:

- **Copy the page.** Open the link, wait for the page, press Ctrl+A and Ctrl+C, then Ctrl+V in the box. The browser
  copies the links too, so there is no need for view-source. The page is filed in
  `data/cache/government_sites/<ST>/`, and its agenda portals and video channels go to
  `bronze.bronze_jurisdiction_meeting_source` (`found_on = 'saved_page_sweep'`, which the survey never clears). The
  nightly portal reader reads the portals from there.
- **Give the right address,** when the one we hold is old. The other address we hold is shown as a suggestion. It is
  never used without a person, because the older of two addresses is often the one that opens.

An old page that names the official website itself is followed: when a small page links to exactly one other site as the
official one, that becomes the address (`correct_url`). Stockbridge, GA was the first case: `cityofstockbridge.com`
points to `stockbridgega.org`. `int_jurisdiction_websites` serves `correct_url` as an `override`; a row in the
`jurisdiction_website_url_overrides` seed still wins.

We never pass a bot check ourselves, and a pasted bot-check page is refused.

### Not built yet

- Running `save_page_queue build` on the owner's machine, where the cache is, and saving the pages.

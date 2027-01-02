---
title: Officials from government directory pages
description: How we read officials and their official contacts from the officials and directory pages a government links to (#3052), by rules in code with no model per page, and the checks every value passes.
sidebar_label: Officials from directory pages
---

# Officials from government directory pages

Issue: [#3052](https://github.com/getcommunityone/open-navigator/issues/3052). The meeting-source survey saves the
links each government website gives to its officials and staff directory (`bronze.bronze_jurisdiction_page_link`,
kinds `officials` and `directory`, #3051). This feature reads those pages and adds the officials it finds to
`contact_official` through dbt.

**Owner, 2026-12-10:** rules in code do the extraction, and no model is called per page. Jev may later act only as a
yes/no gate on short text, checked against a hand-labelled sample of at least 100 pages, and each run needs the owner's
yes and a `--max-usd` cap. Jev never produces a value.

## The reader (built 2026-12-15)

`scrapers.officials.read_pages.page_people(html, source_url, jurisdiction_id, fetched_at)` returns rows for
`bronze.bronze_official_page_person`.

- **Extraction:** the existing rule set in `scrapers.discovery.contact_extract_from_html`. It covers schema.org
  `Person` markup, CivicPlus `Directory.aspx` hCards, CivicPlus council rosters and tables, Caboose layouts, and
  `mailto:` anchors next to a name. Its rows then pass through the same name clean-up and de-duplication.
  `extractor` is `cms:<rule>` (for example `cms:json_ld_person`).
- **Verbatim check:**
  - The name, title and office must appear as whole words in the page's visible text. Scripts, styles and templates
    are removed first, and "Ann Lee" doesn't count inside "Joann Leeds". A row whose name fails is dropped. A title or
    office that fails is left empty.
  - The email must be shown in that text or in a `mailto:` link.
  - The phone must be a whole number shown in the text or in a `tel:` link.
- **Official contacts only (AGENTS.md "Privacy and data ethics"):**
  - An email is kept only on a government domain (`.gov`, `.mil`, `.us`) or on the page's own site's domain
    (`is_official_email`). A free mail provider, a council member's business or a personal domain is dropped, even
    when the page lists it. The official's row stays without it.
  - Generic mailboxes (`info@`, `noreply@`) are not a person's contact and are dropped.
  - Department and office lines are left out, and so is a bare name left with no title, office, email or phone.
- **One row per name per page**, the primary key. When a page names someone twice, the row with more contact details
  wins.

### `bronze.bronze_official_page_person`

One row per page and person: `jurisdiction_id`, `source_url`, `full_name`, `title`, `office`, `email`, `phone`,
`extractor`, `fetched_at`. Primary key (`jurisdiction_id`, `source_url`, `full_name`). The DDL is
`read_pages.CREATE_TABLE_SQL`.

### `bronze.bronze_official_page_read`

One row per page asked for, whether or not it named anyone: `jurisdiction_id`, `source_url`, `outcome`, `body_heading`,
`members_found`, `detail`, `fetched_at`. Primary key (`jurisdiction_id`, `source_url`). The outcome is `members`,
`no_members` (a council page the rules can't read), `not_governing_body`, `blocked`, `robots`, `error`, or `no_page` (the
site links no council page we could find). Count `no_members` by site layout to see which rule to write next.

## Council members (built 2026-12-30)

Mountain Brook, Alabama lists its council on [its own page](https://www.mtnbrook.org/1213/City-Council), and we held
nobody: the job that reads these pages had never been built, and the rules couldn't read that layout.

`scrapers.officials.roster` reads a page whose heading names a governing body (a council, commission, board of
supervisors, select board and so on) and returns its members, with `extractor` `cms:governing_body_roster`:

- At least three members, each with a seat title ("Council Member - Place 2", "Mayor", "District 3"). Fewer is not a
  roster.
- Staff, past members, other committees and people who only appear in the text are left out.
- An email is kept only when it carries the member's own last name. No phone is kept.

## The job

```bash
python -m scrapers.officials.read_pages --limit 100                                       # reads and counts, saves nothing
python -m scrapers.officials.read_pages --jurisdiction-id mountain_brook_0151696 --show --apply
python -m scrapers.officials.read_pages --concurrency 30 --apply                          # every place, largest first
```

- **Which page:** the council links the site survey saved, then the home page and its "Government" page. At most 5
  requests a place. A utility, water, airport, hospital or transit board is not the council (#5944).
- **The mayor (#5907):** when the council page names no mayor, the job opens the site's own "Mayor" page, if a page it has
  read or the "Government" page links one. The heading must be "Mayor" or "Office of the Mayor", and the name must stand
  with the title. A vacant seat, a former mayor, a mayor pro tem or two different names give nobody. This stays inside
  the 5 requests.
- **How it asks:** through `PoliteClient`: it names `open-navigator`, reads robots.txt, asks one page at a time per site
  at least 2 seconds apart, tries the home line once when a site refuses the VPN, and stops at a 403, 429 or bot check.
- **Sites built by scripts (#5904):** some sites answer with an empty page that only a browser can fill. When a page answers
  normally, has scripts, and holds almost no words and no links, it is opened once more in a headless browser that also
  names `open-navigator`. A site that refused us is never opened that way, and a bot check in the browser stops the site.
  Stockbridge, GA (`stockbridgega.org`) was the first.
- **Which places:** cities, towns, townships and counties. A place read in the last 90 days is skipped, so a stopped run
  carries on. Sites that refused us or no longer exist are skipped.
- **What it found:** in a random sample of 120 places (2026-12-30), 23 gave council members, 38 had a council page the
  rules can't read yet, and 45 had no council page we could find.

## Every night, with history (#6065)

Until 1 January 2027 no scheduled job read these pages. Tuscaloosa, AL elected a new District 5 councilor in December 2026
and our list missed her (#6063). `officials-nightly.timer` now runs `hosting.officials_nightly` at 12:45 a.m. Central:

1. **The pages due** (`scrapers.officials.read_pages --due --max-minutes 35`). Places we hold recorded meetings for come
   first. A council the rules can read is read again every 7 days there and every 30 days elsewhere. A place that gave no
   council waits 30 or 90 days.
2. **The past** (`scrapers.officials.archive_history --max-minutes 15`). archive.org keeps dated copies of many council
   pages. Each page is looked up once: at most one copy a month since 2024, one request at a time, at least 2 seconds apart.
   A 403 or 429 from archive.org stops the step. When it refuses one copy with a 403, that page is written down with what
   its other copies gave, so the next night starts at the page after it (#6093).
3. **The build** of `council_member_term`. If it loses more than 10% of its rows, the night counts as failed.

A failed or skipped night sends a phone alert. The morning brief's "Council lists:" line says when it last ran and how many
councils it read ([Job alerts](job-alerts.md)).

**Not rebuilt at night:** `contact_official`, `person_government` and `body_membership`, which the town pages read. They are
tagged `protected_after_drop` ([Nightly rebuild guard](nightly-rebuild-guard.md)). The run counts the councils where a member
came or went (`councils_changed`), and the morning brief says when they need a rebuild by hand.

**The history.** `bronze.bronze_official_roster_sighting` has one row per place, day, source and member. Rows are added and
never changed. `council_member_term` turns them into terms, one row per place, member and unbroken run of reads:

| Column | Meaning |
| --- | --- |
| `first_seen_on`, `last_seen_on` | The page listed the member on these days, so they were serving on any day between |
| `possible_from` | The last read before that, without the member. They joined after it |
| `gone_by` | The first read after it, without the member. They had left by then |

To name the council of a past meeting, take the members whose `first_seen_on` and `last_seen_on` stand on either side of
its date. Between an inner and an outer date we can't tell, so a label says nothing. One read that misses a member never
ends a term, because a page can fail to load whole. Two in a row do. Dates a city states itself (sworn in, resigned) are in
the `official_term` seed.

## Into `contact_official`

`stg_official_page__council` (the newest read of each government, roster rows only) → `int_official_page__council` (the
government's name and state) → the sixth leg of `contact_official`, id `official_page:<md5>`.

- **Gaps only.** A place where another source already lists a council member gets none of these rows. Two sources of
  different dates would otherwise mix two councils into one.
- **The mayor fills its own gap (#5906).** Where another source lists the council but no mayor, the mayor on the
  government's own page still shows.
- **One place per name.** Officials are matched to places by state and name. A government that shares its name with
  another of the same kind in its state is left out, so its council can't show on the other's page. One exception (#5943):
  a city of 20,000 or more stays when every other place of that name has under 5,000 people. Springfield, Missouri
  (168,873) would otherwise lose its council to a township of 312. The small place's page then shows the city's officials,
  as it already did for officials from Open States.

## Who counts as current (#5943)

Until 31 December 2026 anyone whose Open States term ended after 1 January 2024 counted as current, so New York, Seattle,
San Francisco and others showed a past mayor beside the new one.

- **An ended term is over.** An official whose Open States term has ended is not current.
- **A mayor can be confirmed.** Open States often keeps an old end date for a mayor who was re-elected. That mayor stays
  current when the Conference of Mayors or the city's own website still names a mayor with the same last name there. We
  could check 145 mayors with an ended term: 66 were still in office and 79 were not. So one nobody confirms isn't shown.
- **One source, two mayors.** Where CivicPatch lists two people as the current mayor of one place, neither is shown.
- **Empty seats aren't people.** "Position Vacant" and "Janesville City Council", written in a source's name field, are left out.
- **A mayor needs no phone or email.** `GET /api/officials/contacts` names the mayor under `members` when we hold no
  contact, and `source_name` says which list the name comes from.
- **Census names.** The Census Bureau calls Nashville "Nashville-Davidson metropolitan government (balance)". The dbt macro
  `city_match_key` and `place_names()` in `api/routes/official_contacts.py` both turn those names into the everyday one,
  and treat "St." and "Saint" alike. Both are tested on the same names.

## Mayors from the U.S. Conference of Mayors (#5906)

The Conference's "Meet the Mayors" list covers cities of about 30,000 people and more: 1,431 mayors, read 10 May 2026 into
`bronze.bronze_jurisdictions_municipalities_uscm`. `stg_uscm__mayor` → `int_uscm__mayor` → the seventh leg of
`contact_official`, id `uscm:<md5>`.

- **Gaps only.** The government's own website and every other source come first. The list is used only where none of them
  names a mayor.
- **Only while the term lasts.** The list gives each city's next election. Once that date passes, the mayor stops showing,
  because the vote may have changed who holds the seat.
- **One city per name.** A name shared by two cities or towns in a state is left out, with the exception above.
- **The site now refuses automated reading.** On 31 December 2026 it answered 403 over the VPN and from the home line,
  so don't run `scrapers.uscm.download_uscm_mayors` again unless that changes. The download now stops at the first 403
  or 429 and never saves an empty list. The two copies on archive.org we opened (June and November 2026) hold no
  mayors, because the page fills in after a search, but archive.org does have the Conference's election results pages,
  the newest from 12 November 2026.

- **Where they show.** The list gives no phone or email, so `GET /api/officials/contacts` names these mayors under
  `members`, with `source_name` "U.S. Conference of Mayors", and the town page credits it under the name (#5934).

### Newly elected mayors, from archive.org (#5913)

`python -m scrapers.uscm.election_winners --apply` reads one archive.org copy of the Conference's results page (12 November
2026 by default) into `bronze.bronze_uscm_mayor_election`. `stg_uscm__mayor_election` keeps a winner only when the page gives
a plain name: a runoff or any other note gives none.

- A winner comes before the list, for a year after the vote.
- The page doesn't say when a winner takes office, so the title reads "Mayor, elected November 2026". A re-elected mayor
  reads "Mayor".
- The rule on gaps still holds: where another source names a mayor, the winner doesn't replace them.

Smaller cities, such as Mountain Brook, AL, aren't on the list. Their mayors come from their own websites.

## Still to do

- Rules for the council page layouts that gave `no_members`.

---
sidebar_position: 47
title: Meeting documents (agenda and minutes text)
description: Where the text of meeting agendas and minutes comes from, the bronze table that holds it, and how to rerun each reader.
---

# Meeting documents (agenda and minutes text)

Issue #2010. `public.event_meeting_document` carries the agenda and minutes of a meeting, and its `content`
column is the document's text. Three readers fill that text. All of them write to one table,
`bronze.bronze_meeting_document_text`, keyed `(jurisdiction_id, url_sha256)`, where
`url_sha256 = encode(sha256(convert_to(url, 'UTF8')), 'hex')` of the trimmed document URL. The staging models
(`stg_scraped_meeting_documents`, `stg_suiteone_meeting_documents`, `stg_platform_meeting_documents`) compute the
same key, and `event_meeting_document` left-joins the text on it.

| Source | Reads | Command |
| --- | --- | --- |
| Homepage crawl | Agenda and minutes PDFs found on county, municipality, and school-district websites (`jurisdiction_type` disambiguates 7-digit NCES ids from Census place geoids, #400) | `python -m scrapers.meetings.doctext --state AL` |
| SuiteOne | SuiteOne portal PDFs | `python -m scrapers.suiteone.doctext --jurisdiction-id tuscaloosa_0177256` |
| Meeting portals | `agenda_url` / `minutes_url` in `bronze.bronze_platform_meeting` (Legistar, Granicus, CivicPlus Agenda Center, Swagit, CivicClerk) | `python -m scrapers.platforms.doctext` |

## Portal documents

`scrapers.platforms.doctext` downloads each linked document of a meeting that has a `jurisdiction_id` and a
`meeting_date` (the rows `stg_platform_meeting_documents` publishes). It sniffs the content:

- a PDF is read with PyMuPDF (`pymupdf_text`); a scanned PDF with no embedded text is `empty_needs_ocr`;
- an HTML agenda viewer has its visible text read (`html_text`);
- anything else is `not_pdf`, and a failed download is `error` (retried on the next run).

Nothing is invented. Swagit listings carry the date in the meeting's row (sibling `<td>` or after `<br>`), so
`scrapers.platforms.public_portals.meetings_from_swagit` parses the row date and Swagit agenda links are selected
for document text extraction (#2013).

CivicClerk portals (`*.api.civicclerk.com/v1/Events`) return 15 events per page with `@odata.nextLink`. The reader
follows `@odata.nextLink` (without `$top`, which OData decrements across pages) until `--since` or the page limit,
and maps `publishedFiles` entries to `https://<tenant>.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=<id>,plainText=false)`:
`Agenda` / `Agenda Packet` populate `agenda_url`, and `Minutes` or `Other` files named `Minutes` / `Synopsis` populate
`minutes_url` (#2011). Registered portals (including Tuscaloosa, `tuscaloosa_0177256`) live in
`scrapers.platforms.discover.REGISTERED_PORTALS` and run automatically alongside the survey portals.

It identifies as `open-navigator`, waits `--min-interval` seconds (default 1) between requests to one host, and
stops requesting a host for the rest of the run after an HTTP 403 or 429 from it (AGENTS.md, "Scraping"). When a
portal redirects to a virtual-hosted S3 bucket whose name contains an underscore (such as Granicus's
`granicus_production_attachments.s3.amazonaws.com`, which fails Python's wildcard TLS check), the fetcher rewrites
the redirect target to path-style `https://s3.amazonaws.com/<bucket>/<key>` while keeping the original portal URL
as the stored `(jurisdiction_id, url_sha256)` key (#2022).

```bash
python -m scrapers.platforms.doctext --dry-run                  # counts per platform and host, no downloads
python -m scrapers.platforms.doctext --platform legistar --limit 200
python -m scrapers.platforms.doctext --platform granicus --min-interval 2
```

Already-read documents are skipped, so a rerun resumes. Scanned rows can be read later with
`python -m scrapers.meetings.doctext --state XX --ocr`.

### Upcoming agendas are read again (#2026)

An agenda is posted a few days before its meeting and is often amended at the same address. So a document of a
meeting dated today or later is read again once its last read is 20 hours old (`REREAD_HOURS`, under a day so the
next night's run always picks it up). Past meetings keep the skip-if-done rule. Each read stores what the server said
about the file: `source_etag`, `source_last_modified` and `source_length` (nullable; rows read before #2026 have
none), so a changed agenda can be seen in the table. The run logs how many documents of upcoming meetings it read.

A re-read is a conditional GET (#3183): the stored `source_etag` and `source_last_modified` go back as `If-None-Match`
and `If-Modified-Since`, on every redirect hop. A `304 Not Modified` keeps the stored text, method and stamp and moves
only `extracted_at`, and the run logs it as unchanged. A document never read, or read from a server that gave neither
header, is fetched in full as before.

The nightly crawl reads the portals and then their documents every night (`.claude/commands/nightly-crawl.md`,
step 1b, #3180).

## The table was lost and must be refilled

`bronze.bronze_meeting_document_text` was lost in the 2026-11-30 bronze drop. Each reader recreates it from the
shared DDL in `scrapers.suiteone.doctext` when it runs. `event_meeting_document` left-joins it, so **refill it
(all three readers) before rebuilding `event_meeting_document`**, or the rebuild loses the document text.
After a refill, rebuild that one model by name and compare the count of documents with content to the count
before (4,960 with more than 50 words on 2026-12-05).

## Tuscaloosa's SuiteOne archive is served from a snapshot (#2044)

Tuscaloosa's SuiteOne documents can't be rebuilt from their source. Their bronze rows
(`bronze_events_meetings_municipalities_scraped`) were lost in the 2026-11-30 drop, and the SuiteOne portal is dead
(#394, #442), so `stg_suiteone_meeting_documents` returns no Tuscaloosa rows. Before the #2010 rebuild, the 2,626
SuiteOne rows still in `gold.event_meeting_document` (all `tuscaloosa_0177256`, 469 with text) were copied to
`bronze.bronze_suiteone_document_snapshot_20261206`, with a `pg_dump` kept on the owner's machine.

- `event_meeting_document` serves every snapshot row that no live row has (the `served` CTE). A live row with the same
  `event_meeting_document_id` always wins, so a SuiteOne city that is crawled again replaces its own snapshot rows.
- The snapshot is a declared dbt source (`dbt_project/models/staging/_staging.yml`). Its columns are the mart's, text
  included, so its documents keep their text even if `bronze_meeting_document_text` is refilled without them.
- `dbt_project/tests/assert_suiteone_archive_documents_are_served.sql` fails, at error severity, for any snapshot row
  the mart no longer serves. The nightly crawl stops before publishing when it fails, so a rebuild that loses the
  archive never reaches Neon. `guard_no_shrink` alone can't catch it: new portal documents raise the total.
- Never drop the snapshot table. Tuscaloosa's meetings since March 2026 come from CivicClerk
  (`stg_platform_meeting_documents`, #2011), so nothing will ever replace the older archive.

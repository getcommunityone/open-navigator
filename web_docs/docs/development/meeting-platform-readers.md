---
sidebar_position: 46
title: Meeting platform readers (Granicus and Legistar)
description: How CommunityOne Navigator reads meetings from Granicus, Legistar, and the other public meeting vendors, and what lands in bronze.
---

# Meeting platform readers (Granicus and Legistar)

Issue #536 (epic #530). Most local governments publish their meetings on Granicus and
Legistar, not on YouTube. The package `scrapers.platforms` reads both and lands every
meeting in bronze.

## What runs

```bash
# dry run: the #460 survey's portals, then 20 more Legistar portals found by URL pattern
python -m scrapers.platforms.run --data-center --pattern-target 20
# write to the local warehouse
python -m scrapers.platforms.run --data-center --pattern-target 20 --apply
# every known portal, 16 hosts at once (the default; --concurrency 1 reads one portal at a time)
python -m scrapers.platforms.run --known-sources --since 2026-11-01 --concurrency 16 --apply
# one portal
python -m scrapers.platforms.run --legistar-client dakota --jurisdiction-id dakota_27037 --apply
# the Colab Whisper queue (#489) as TSV
python -m scrapers.platforms.run --export-whisper-queue data/cache/platform_meetings/whisper_queue.tsv
# board names for CivicPlus agendas and minutes we already hold (#5716)
python -m scrapers.platforms.run --platform civicplus_agenda_center --missing-board --apply
# the portals due tonight, as the nightly job reads them (#5725)
python -m scrapers.platforms.run --due --max-minutes 100 --apply
```

**What `--known-sources` reads.** Three lists, each portal once: the portals the website survey found, the ones registered
in `discover.REGISTERED_PORTALS`, and every Legistar, Granicus, CivicClerk and PrimeGov portal we already hold meetings from
(#5160). The third list matters when a government's own site refuses the survey or doesn't link its portal: until December
23, 2026, nine such portals (Milwaukee, Pittsburgh, Mesa, Cleveland and Newark among them) had not been read since
November 17.

**Discover's website-read feed (#5154).** During Discover's website-read phase (`load_missing_county_channels.py`),
known meeting-platform links on government homepages are recorded in `bronze.bronze_meeting_page_found`
(`kind = 'platform'`) with no extra HTTP fetch. Under `--order largest-first --load`, before the band's YouTube search
phase starts, readable targets are converted via `scrapers.meeting_pages.find.platform_targets_from_links`
(`found_via = 'discover_website'`) and read through `read_targets` (one request at a time per host, last 45 days),
landing in `bronze.bronze_platform_meeting`. Places with held meetings on 2+ distinct dates in the last 30 days then skip
YouTube search and are marked checked.

| Module | Reads |
|---|---|
| `scrapers.platforms.legistar` | `webapi.legistar.com/v1/<client>/events`, then `/events/<id>/eventitems` for the agenda items and minutes notes |
| `scrapers.platforms.granicus` | `<host>/ViewPublisher.php?view_id=N`, its RSS, and the caption track a `MediaPlayer.php` page links |
| `scrapers.platforms.municode` | a Municode Meetings portal (`<place>-<st>.municodemeetings.com`): every page of its meeting table, with the agenda, packet and minutes files (#4433) |
| `scrapers.platforms.public_portals` | CivicClerk, CivicPlus Agenda Center, eScribe, Swagit, CivicWeb, IQM2, PrimeGov (in `scrapers.platforms.primegov`), Cablecast. NovusAGENDA's listing parser remains for a saved page; the crawl does not open those hosts (#3237, 2026-12-15) |
| `scrapers.platforms.own_site` | a government's own agendas page (#4572): the dated agenda and minutes files linked on it |
| `scrapers.platforms.powerdms` | a government's PowerDMS public library (#538): the dated agendas and minutes in it, and nothing else |
| `scrapers.platforms.google_drive` | a government's public Google Drive folder (#4573): dated agenda and minutes files via Drive API v3 with an API key (no sign-in); awaiting the 20-folder live quota measurement |
| `scrapers.platforms.public_video` | a government's Vimeo user, showcase, channel, or video, from Vimeo's public JSON list. A single clip whose `/api/v2/video/<id>.json` answers HTTP 404 is empty (the clip is not public), not an error (#3237). The English captions in Vimeo's player are kept with the meeting, timed words and all, for the 50 newest videos whose words we don't hold (#5919). They are read after every Vimeo list, and never replace a VidNavigator transcript; a video whose owner limits where it plays is not asked for |
| `scrapers.platforms.discover` | portals from `bronze_jurisdiction_meeting_source` (#460), then Legistar client slugs by URL pattern |
| `scrapers.platforms.store` | idempotent upserts into the bronze tables below |

A CivicClerk meeting's video link is its YouTube video, else the outside link the government gave, else the file
CivicClerk hosts (`mediaSourcePathMp4`, then `mediaStreamPath`), when the event says it has media (#5753).

## Many portals at once, one request per host (#3562)

`--concurrency N` (default 16) reads up to N portals at the same time, each on a different host.
The rules in `AGENTS.md` (Scraping) still hold for every host:

- **One request at a time per host.** Portals are grouped by the host their reads go to
  (`scrapers.platforms.run.target_host`), and each group is read one portal after another by one
  worker. The client's per-host lock (`PoliteClient._raw_get`) also covers any other request to
  that host, such as a robots.txt or a caption file.
- **A shared vendor host counts as one host.** Every Legistar client is read from
  `webapi.legistar.com`, so all Legistar portals form one group. Every Vimeo portal reads
  `vimeo.com`, and `player.vimeo.com` and `api.vimeo.com` share its lock and pace
  (`scrapers.platforms.http.pace_key`). Any other vendor that serves many governments from
  one hostname (for example `go.boarddocs.com`, once it has a reader, #3181) groups the same way,
  because grouping is by hostname.
- **A 403, a 429 or a bot-check page stops that host for the rest of the run.** Every later
  request to it fails at once as `blocked`, and nothing is sent. Other hosts carry on. The one
  home-line retry for a 403 over the VPN (#3394) still comes first. A Legistar client's own JSON
  error (token required, not configured) is per client and doesn't stop the host.
- Results, the report JSON and the history outcomes keep the order of the targets. The report
  adds `concurrency` and `hosts_stopped` (host and reason).

At one portal at a time, the 3,131 portals the survey found but never read took about 17 hours
(launch discovery audit, 2026-12-14). The Legistar group is still read one client at a time,
so a run lasts at least as long as that group.

## Meeting dates (#3562)

The audit found meetings saved with no date (Granicus 3,961, Municode Meetings 1,137, IQM2 90,
CivicWeb 64, eScribe 52). A meeting with no date never reaches "Coming up", and `--since` can't
drop it. The readers now look for the date in the page fields they already have, through
`scrapers.platforms.dates` (`find_date`, `url_date`):

| Reader | Where the date comes from, in order |
|---|---|
| Granicus `ViewPublisher.php` | the date cell, any cell, the whole row (a `<th>` included), then a date in a linked file name (never the `*.php?clip_id=` viewer links) |
| Granicus RSS | `pubDate` (an ISO timestamp now parses too), then the item title |
| Municode Meetings (`meetings_from_municode`) | the row's `date-display-single` `content` timestamp, then its `MM/DD/YYYY` text |
| IQM2, CivicWeb, NovusAGENDA, Cablecast (`meetings_from_listing`) and eScribe | the link's text, `title` or `aria-label`, then a date in its URL, then the nearest enclosing row that names exactly one date |

The forms read include `12/02/2025 - 06:00 PM`, `Council 12-02-2025`, `2025-12-02T18:00:00`,
`Sept. 9, 2025`, `October 7th, 2025`, `02 Dec 2025` and `Minutes_07152025.pdf`. A year before
1990 or more than two years ahead is refused. A row climb stops at a list container (`table`,
`ul`, ...) or at the first ancestor naming two different dates, so one meeting's date never lands
on another's link. A meeting whose page names no date still gets none. Re-running a portal
updates `meeting_date` in place.

## CivicPlus board names (#5716)

A CivicPlus Agenda Center page lists files board by board. The reader keeps both facts in the columns bronze already has:

- **`body_name`** is the heading (`h2`) of the list the file's row is in. A page or list with no heading gives none.
- **`title`** is the words of the row's agenda link. A row with only minutes takes the link's accessible name without the
  date and `View Agenda`. The `Agenda` button in the download menu is never a title.

The meetings found, their ids, dates and links are the same as before. A later read can change a held `body_name` or
`title`, but never clears one.

**Reading the held pages again.** `--platform civicplus_agenda_center --missing-board` takes its list from the warehouse:
the known portals with a meeting that has no board, places with the most recent recordings first. It asks each portal for
its one page (and its robots.txt). `--limit N` reads at most N portals, `--state-code` keeps one state, and nothing is
written without `--apply`. It reads 4 hosts at once unless `--concurrency` says otherwise (other runs default to 16).

- A row already held keeps its government, and its agenda and minutes links stay when the page no longer shows them.
- A 403, a 429 or a bot check stops that host, under its `www` name too. Five refusals in a row, or ten in all, stop the
  whole run, because CivicPlus runs many of these sites and the last full read (2026-12-20) drew 65 answers of 429.
- A second run goes on where the first stopped. It skips portals already read (their portal row's `detail` says how many
  meetings came `with a board`), portals whose robots.txt disallows the page, and for 7 days portals that refused, with
  their `www` or non-`www` twin. Portals that gave a connection error are tried again, and so are pages that have files
  but gave no board, since the names may not have been read.
- A site stored both with and without `www` is read by one worker, one address after the other.

**Only the lists on the page.** The page shows one year for each board, the newest one with files. Once a board posts a
2027 agenda, its 2026 files are no longer on the page and get no board from this read. On 2026-12-30, 344 portals already
held a 2027 file. Reading the older year lists would take more requests and is not built.

**Timed sample (2026-12-30, 8 hosts at once, written to the local warehouse).** 23 portals (20 places) in 69 seconds of
reading, 3.0 seconds a portal. 18 answered and 5 gave a connection error; all 5 answered in a later dry run. None refused.
Every meeting on an answering page had a board. At the 18, 5,124 of 5,829 held agendas and minutes now have one. Of the
5,242 held before the sample, 4,537 (86.6%) got one; the rest were not on the page. After the sample 1,956 portals were
left, about 1 hour 40 minutes at the same speed, or about twice that at the default of 4 hosts.

**On the site.** The board and title arrive at the next nightly rebuild.

- A CivicPlus row is one file, so the upcoming and place meeting lists key it by the file's own id
  (`platform_meeting_file_key`), never by board: a regular meeting and a work session on one day stay two. Copies of one
  file under two addresses of a site (`www`, or an old and a new domain) are one row.
- A board's body type never matches a CivicPlus file to a recorded or Open Publica meeting; only a day with exactly one
  of each does, as before.
- Files whose title says the meeting is off drop out of both lists
  ([Upcoming meetings](upcoming-meetings.md)).
- A title or board with unsafe words is not listed (`api/content_safety.py`).

**Checked on the 20 sampled places (2026-12-30, the marts' SQL run read-only).** No file is lost to a shared board name.
Of 4,312 files in the built place list, 222 are not listed by the new SQL: 182 have cancelled titles; 39 were listed
twice (`www` and not) on a day with one recorded meeting, and merged they now count as that meeting; 1 the old SQL drops
too.

## The nightly read (#5725)

Agendas, minutes and upcoming meetings used to arrive only when a person started the reader. `platform-nightly.timer`
runs `python -m hosting.platform_nightly` at 1:55 a.m. Central, on the local warehouse only.

**Why 1:55.** The warehouse backup runs from 10:00 p.m. to 1:50 a.m., and each of its dumps holds the dbt build lock, so
a build started at 12:30 would wait for it. `topic-nightly` starts at 5:30 and reads what this job rebuilds. In between
run the archive.org job (2:00, one short build at about 2:05), Open Publica (3:00), news (4:00) and meeting places (4:30 to
about 4:40). The YouTube read runs at the same hours, on other sites. Reading needs no build lock, so this job reads beside
them and builds last.

| Step | Command | At most |
|---|---|---|
| Read the portals due | `scrapers.platforms.run --due` | 100 minutes, and 10 for those already started |
| Text of coming meetings' agendas, soonest first | `scrapers.platforms.doctext --upcoming` | 15 minutes |
| Text of the last 60 days' agendas and minutes | `scrapers.platforms.doctext --days 60` | 30 minutes |
| Pick up to three items from each agenda | `scrapers.platforms.agenda_items` | 10 minutes |
| Take the picture of each new Reels clip on a city's own portal (#6055) | `ingestion.meetings.reel_stills` | 5 minutes |
| Wait for another dbt build | | 45 minutes, and never past 5:00 |
| Rebuild the meeting lists | `dbt build` | |

A step that fails doesn't stop the ones after it: what landed is built, then the night counts as failed and the alert names
the step. A text or items step that runs out of time is not a failure (`out_of_time` in the night's line). Each file is
saved as it is read, and the next night goes on from there.

**The build never starts between 5:00 and 5:30.** `topic-nightly` starts at 5:30 and gives up its whole night when another
build is running, and these tables took 10 to 20 minutes to build on 2026-12-31. If the build has no turn by 5:00, it is
skipped with an alert, and the next night publishes what was read.

**Which portals.** `--due` takes its list from the warehouse (`scrapers.platforms.discover.due_targets`): what each
portal answered last time (`bronze_platform_portal`) and the dates of its meetings (`bronze_platform_meeting`).

| Group, in reading order | Which portals | Read again after |
|---|---|---|
| Meeting this week | a meeting today or in the next 7 days | 20 hours |
| Active | a meeting in the last 14 days | 68 hours (every third night) |
| Quiet | any other portal | 140 hours (every sixth night) |
| Not set up | the vendor has no public list for it, or asks for a token | 30 days |
| Refused | answered 403, 429 or a bot check | 30 days |

**A portal unread for 140 hours comes before every other,** and one unread for a multiple of that comes sooner still. So
every portal gets its turn, however few a night can read. After those, the groups come in the order of the table, and within
a group the portal read longest ago comes first. A portal whose last read failed stays in the group its meetings put it in:
one failure may be ours (a name lookup that failed, say) and must not cost a town a month.

A portal that `robots.txt` disallows is never read. While a site refuses, it is not asked again for 30 days, under its
`www` name too. BoardBook, eBoard and PowerDMS serve every government from one host, so one refusal there waits 30 days for
all of them.

**A refused host is remembered.** A 403, a 429 or a bot check stops the host for the whole run, whichever portal got it.
The host is also written to `data/cache/platform_meetings/refused_hosts.json`, and for 7 days neither the `--due` read nor
the text read asks it for anything. This covers Legistar and Vimeo too, where every government shares one host. The text
read also leaves out the sites of portals that refused in the last 30 days.

**eBoard is paused.** Every school board shares one eBoard host, and it answered one board with an Incapsula page on
2026-12-31. Until a person has checked whether that was a bot check (#5885), eBoard is on `PAUSED_PLATFORMS` in
`discover.py`, and neither read asks for it.

PrimeGov portals are read one after another, 2 seconds between requests (#5748), and one refusal ends PrimeGov for that
step. This holds for the portal read and for the text read. The text read also keeps the 2 seconds between the last file of
one portal and the first of the next.

Not on the list: a government's own website, Cablecast, NovusAGENDA and ParentSquare. They have no reader for
this, or another command reads them.

**How a night stops.**

- No new portal is started after `--max-minutes` (100 for the job). Those already started finish.
- A platform that refused 5 portals in a row, or 10 in all, gets no new ones that night. The others go on.
- A refused host is not asked for anything more that night. The text read saves the refusal the moment it gets it, so a step
  stopped at its time limit has already kept it.
- The morning brief says how many sites refused us, which platforms were stopped that night, and which were not asked at all
  because their one host (BoardBook, Legistar, PowerDMS, Vimeo) refused us lately.
- At most 4 CivicPlus portals are read at once. One vendor runs them, and it answered 429 to 16 at once (2026-12-20).
- If our own network fails, the night writes down no errors. After 25 failures in a row, from portals that answered last
  time, the read stops.

**Nothing held is lost.** A `--due` read looks 45 days back and at everything ahead (`--since` changes that). A link,
date, title, board, video, agenda or minutes text or vote already held is never emptied because a page no longer shows
it, and a meeting's transcription state never goes backwards. A CivicPlus portal keeps its "board names read" note. The
counts of new meetings and new links come from the warehouse, before and after each write. No run empties a held title
or board name; the other protections are for `--due` only.

**What the job rebuilds.** It rebuilds `platform_meeting`, `place_platform_meeting` and `upcoming_meeting`
through the [guarded rebuild](nightly-rebuild-guard.md) (waiting up to 45 minutes for another build), and clears the local
API's cache. A failed night, or one whose build was skipped, sends a job alert, and the
[morning brief](job-alerts.md) says how the night went. Each night adds one line to
`data/cache/platform_nightly/runs.jsonl`.

**Not rebuilt: `event_meeting_document`,** the list of agenda and minutes files. It is tagged `protected_after_drop`
(#1825), so only the owner can release it for a nightly build. Until then, a newly read agenda or minutes file shows in
the meeting lists but not where only that list is read.

**It never holds up a reader of the tables.** `ALTER TABLE` and `CREATE INDEX` wait for whoever is using a table, even when
there is nothing to add, and everyone after them waits too. On 2026-12-31 one waited behind a dbt build, and the local
site waited behind it. So the readers look in the catalog first and change a table only when something is missing. Such a
change gives up after 5 seconds (`scrapers.youtube.schema_guard`).

**How long a full round takes (measured 2026-12-31).** There are 5,669 portals to read: 1,684 with a meeting this week,
1,014 active and 2,971 quiet.

- **Portals: 1,357 an hour, measured** on 40 portals taken evenly from the list (39 read, 1 refused, 106 seconds). That is
  about 2,260 in a night's 100 minutes.
- **Every portal at least once a week, calculated.** The list's order was run over the real portals for 120 nights, with a
  nightly limit for CivicPlus, Legistar and Vimeo taken from the sample. At 2,260 a night every portal is read within 6
  nights, and one with a meeting this week every night, sometimes every second. At 1,500 a night the weekly read still
  holds, and those with a meeting this week are read about every second night. At 800 a night it doesn't: a quiet portal
  then waits up to 11 nights. Portals that refused us or have no public list are not counted.
- **What held the sample back:** after each portal the reader counted the rows held for it by going through the whole table,
  while every other portal waited. An index (`bronze_platform_meeting_portal_idx`) was added after the sample. The speed with
  it has not been measured. The first nights will show it: compare `portals_read` with `portals_left`.
- **Text: about 8,200 files an hour** on the sample's places (149 files in 65 seconds); 4,500 an hour on a big run (#5814).
  16,747 files of the last 60 days were still unread, so at 4,500 an hour the 30 minutes a night need about 8 nights for
  them, longer with the new files that come in. The newest are read first.
- **Items:** 132 agendas in 5 seconds; 54 had items to show.

```bash
# time it again: 40 portals taken evenly from the whole list, so the sample has a night's own mix
python -m scrapers.platforms.run --due --sample 40 --apply --summary-file data/cache/platform_nightly/sample.json
```

## Bronze

- `bronze.bronze_platform_meeting`: PK `(platform, meeting_uid)`. One row per meeting,
  with its date, body, title, agenda, minutes and video URLs, the agenda and minutes
  text the platform serves, and `transcription_status`.
- `bronze.bronze_platform_meeting_caption`: PK `(platform, meeting_uid)`, FK to the
  meeting. Caption text and `{start, duration, text}` cues.
- `bronze.bronze_platform_portal`: PK `(platform, portal)`. Each portal read or probed
  has a status: `ok`, `empty`, `robots_disallowed`, `blocked`, `not_configured`,
  `token_required` or `error`. A portal that couldn't be read is recorded, not dropped.
  `robots_disallowed` means the host's robots.txt was read and forbids the URL (or answered
  5xx). A robots.txt that times out or can't be reached is recorded as `error`, because it
  says nothing about the host's rules (#1503); the next run tries the portal again.

- `bronze.bronze_meeting_document_text`: PK `(jurisdiction_id, url_sha256)`. The text of the agenda and minutes files the
  rows link to, read by `scrapers.platforms.doctext`.
- `bronze.bronze_meeting_agenda_item`: PK `(jurisdiction_id, url_sha256)`. Up to three items per agenda (see
  [What is on the agenda](#what-is-on-the-agenda-5814)).

Re-runs update rows in place. A Legistar meeting whose `EventLastModifiedUtc` hasn't
changed is skipped, and its event items are not fetched again.

## Where it flows

- `stg_bronze_platform_meeting`, `stg_bronze_platform_meeting_caption`: typed staging.
- `stg_platform_meeting_documents` goes into `event_meeting_document` as its third
  source (`source` = `legistar` or `granicus`). Its `content` is the platform-served
  agenda or minutes text, so `data_center_agenda_item` and document search read it.
- `stg_bronze_platform_meeting_caption` goes into `event_documents` as a `transcript`
  whose `video_id` is `'<platform>:<meeting_uid>'`.
- `platform_meeting` (gold): one row per meeting, FK `jurisdiction_id` to `jurisdictions`.
- `stg_platform_meeting__whisper_queue`: videos without captions (`queued_whisper`).

### A page for a meeting recorded on Vimeo (#5915)

A platform meeting whose recording is one Vimeo video opens on our own page, `/meetings/platform/<platform_meeting_id>`,
from every list that shows its card. The page plays the recording in Vimeo's own player, from the second in `?t=` when
there is one. It shows the town, the day and links to the agenda, the minutes and Vimeo, and says that we haven't read
the meeting. Nothing is downloaded or re-hosted. Meetings on the other platforms still open the government's page.

It reads `GET /api/meetings/platform/<platform_meeting_id>`: the same card as in `GET /api/meetings`, from
`public.place_platform_meeting`, or 404 when we hold no such meeting or its date is still to come.

### What is on the agenda (#5814)

A town page used to list six cards that all said "Agenda". Each card now names up to three items from that agenda, in the
agenda's own words.

```bash
# 1. read the agenda files of recent and coming meetings, newest first
python -m scrapers.platforms.doctext --days 60 --concurrency 12
# 2. pick the items (nothing is fetched, no AI)
python -m scrapers.platforms.agenda_items --workers 4
# 3. rebuild the table the site reads
dbt build --select place_platform_meeting
```

- **Reading the files.** Sites are read side by side, but each site gets one request at a time. A 429, or a 403 that the
  one home-line retry doesn't clear, stops that site, and five CivicPlus sites in a row that refuse or don't answer stop the rest of that platform. A run can be stopped and started again: it takes up where it left off.
- **Picking the items.** Rules, not a model. An item is kept when it names something to decide or hear, such as an ordinance,
  a rezoning, a contract or a budget. A numbered item about an everyday matter (parking, a street, a park) counts too, after those.
  In a packet, the agenda comes first: the resolutions and old minutes behind it are used only when the agenda gives nothing. Roll call, minutes, reports, bills to pay, closed sessions and staff matters are left out.
  Words come off the front and the end ("Consideration of", a file number); nothing is summed up or added.
- **One person's case is left out whole:** variances, appeals, and anything "filed by" or "application from" someone. The
  applicant is often named in a way no filter can tell from a firm. An item that the shared privacy filter would change, or
  that touches health or another sensitive matter, is left out too.
- **Changing a rule:** raise `RULES_VERSION`, and the next run picks every agenda again.
- **Where it shows.** `place_platform_meeting.agenda_items` (`text[]`, null when not read or nothing passed), then
  `agenda_items` on `GET /api/meetings`, which drops unsafe text. The town page, its meeting list and the feed show it.
- **What it can't read.** A scanned agenda has no text, so its card has no items. Neither does an agenda whose items can't
  be told apart.

### Topic, question, and cause links for platform documents (#545, #4636)

Platform meetings such as Legistar serve agenda and minutes text instead of video transcripts, so the
transcript- and meeting-grained link models do not see them. Rather than changing the grain of those
downstream models (which power `video_id`-keyed browse counts and `event_meeting_id`-keyed AI views),
agenda and minutes text in `event_meeting_document` (`document_type in ('agenda', 'minutes')`,
`word_count > 0`, `state_code is not null`) is matched by three sibling document link marts — with **no**
YouTube junk-channel gate (`event_youtube_with_jurisdiction` continues to apply only to YouTube
transcripts):

| Model | Scope | Key / FK | Notes |
|---|---|---|---|
| `topic_document_link` (#4636, #4655) | Curated topics only (`int_topic_phrase`, `curated_topic_link_rule.min_phrase_hits`) | PK `md5(topic_id \|\| '\|' \|\| event_meeting_document_id)`; FKs to `civicsearch_topic`, `event_meeting_document`, nullable `jurisdictions` | Verbatim `<mark>` `evidence_passage` + `screen_first_person_status` (#1135); GIN head + `int_meeting_document_tail_chunk`. Served via `publish_public_serving` and `GET /api/topics/{topic}/meetings-by-place?include_documents=true`. |
| `question_document_link` (#545) | Curated policy questions (`curated_policy_questions` aliases, 1 phrase hit) | PK `md5(question_id \|\| '\|' \|\| event_meeting_document_id)`; FKs to `policy_question`, `event_meeting_document`, nullable `jurisdictions` | Verbatim `<mark>` `evidence_passage`; first-person status screen on the immigration question (#1135); GIN head + `int_meeting_document_tail_chunk`. Built in the warehouse; serving/API wiring is a separate follow-up. |
| `cause_document_link` (#545) | EveryOrg causes (`int_cause_phrase`, >= 2 distinct keywords) | PK `md5(cause_id \|\| '\|' \|\| event_meeting_document_id)`; FK to `event_meeting_document` and nullable `jurisdictions`; dbt `relationships` test to `stg_everyorg__cause` (view) | Link counts and metadata only (no verbatim quote); GIN head + `int_meeting_document_tail_chunk`. Built in the warehouse; serving/API wiring is a separate follow-up. |

**Why existing models keep their grains:**

- `int_transcript_keyword_topic` (and `topic_document_link` stays curated-only): `int_transcript_keyword_topic`
  is `video_id`-grained and feeds `int_browse_entity_transcripts`, `topic_meeting`, and
  `topic_place_meeting`. Non-curated CivicSearch keyword vocabulary is generic and noisier than curated
  phrases, so `topic_document_link` stays scoped to curated topics.
- `int_question_transcript_link__match` / `question_transcript_link`: strictly `(question_id, video_id)`
  for transcribed recordings (with caption jump times) and gated by `event_youtube_with_jurisdiction`.
- `int_transcript_keyword_cause`: strictly `(video_id, cause_id)` for `int_browse_entity_transcripts`.
- `int_meeting_cause` / `meeting_cause_link`: strictly `(event_meeting_id, cause_id)` for AI-analyzed
  meetings (almost no Legistar documents join to `event_meeting`).

## Decisions

**A government's own meeting archive is read (2026-11-28).** The owner directed that
agendas, minutes, video and captions on the vendors named in `AGENTS.md` are that
government's public record, read the same way as its YouTube channel. Granicus serves
`User-agent: *` / `Disallow: /` and lets in only named search engines. The reader still
identifies as `OpenNavigatorMeetingReader`. It fetches a page on those hosts when
Googlebot, Slurp, or msnbot may fetch it. A rule that disallows those engines too, and
a 403 or 429, still stops that portal. The reader does not send a search-engine user
agent and does not go around a challenge page (#443).

**Agenda and minutes PDFs on a host that disallows every crawler stay as URLs.** The
Legistar document hosts (`<client>.legistar1.com`) are not the meeting archive the
exception covers. Text still comes from the Legistar Web API. For a government on both
platforms, the Legistar event's Granicus clip id becomes the video URL on the
government's known Granicus host (`video_url_source='granicus_clip'`).

**Agenda and minutes text comes from the API, not from the PDFs.** The PDFs are on
disallowed hosts, so only their URLs are kept. The text comes from the Legistar event
items: item titles and agenda notes for the agenda; minutes notes (RTF converted to
plain text), actions and vote results for the minutes.

**Captions are read only where the platform serves them and robots.txt allows it.**
Legistar serves no captions. A video without captions is marked `queued_whisper` for
the Colab Whisper runner (#489) and is never transcribed here. Before that runner
downloads a video, it must check the video host's robots.txt.

**A Legistar portal found by URL pattern counts only when it is confirmed.** The Web
API must serve the slug, and the slug's calendar page must name the government and its
state. Granicus and the other vendors are not guessed by URL pattern, except Municode Meetings (below). Otherwise
only a portal the government's own site linked is read.

## Municode Meetings (#4433)

Municode Meetings serves each government at `<place>-<st>.municodemeetings.com` (Kingsport, Tennessee:
`kingsport-tn`). It is a public meeting platform in AGENTS.md, and `municodemeetings.com` is on the public meeting host
list in `scrapers/platforms/http.py`.

**Reading a portal.** `scrapers.platforms.municode` reads the portal's meeting table, 25 meetings a page, newest
first, then `?page=1`, `?page=2` and so on until a page is empty, repeats the one before, or holds only meetings older
than `--since`. Each row gives the date and time, the meeting name, and the agenda, agenda packet and minutes PDFs on
Municode's file store (`mccmeetings.blob.core.usgovcloudapi.net`). The packet goes in `raw.packet_url`, and in
`agenda_url` when there is no agenda. A meeting is logged from its agenda or minutes whether or not it has a video.
A video link opens the meeting's own page, not a video file, so such a meeting has `has_video` set and no
`video_url`. The body isn't on the page apart from the meeting name, so `body_name` stays empty. `meeting_uid` is
`<host>:<md5(detail url)[:16]>`, the id the generic link reader gave these rows before, so a re-read updates them.
Each row's text copy on `meetings.municode.com` is never read: that host answers with a bot check. Pacing is the
portal's robots.txt Crawl-delay (15 seconds on the portals read so far): about 8 minutes for a portal with a
30-page history.

```bash
python -m scrapers.platforms.run --known-sources --platform municode_meetings --since 2023-01-01 --apply
```

**Finding every portal.** Municode publishes no list of its portals. The bare domain redirects to CivicPlus, the
certificate logs show one wildcard certificate, and `meetings.municode.com` is bot-checked. The survey guessed a
portal only when the government's own site failed, and it confirmed a guess by the page naming the place, which a
Municode portal page never does (it shows a logo). Kingsport was missed that way. So
`python -m scrapers.discovery.municode_sweep` guesses each government's portal from its name and state:

1. The guesses come from the patterns of the portals we already knew: `kingsport-tn`, `wallercounty-tx` and
   `wallerco-tx` for a county, `bladensburgtown-md` and `<name>city-<st>` for every city and town (our city/town
   label doesn't follow each state's legal class: Bladensburg, Maryland is a town we label a city), and `calumet-il`
   for Calumet City. A first word is tried for a longer name. `calumet` could be another place's name too, so it is
   judged like a first word (step 4).
2. **TLS handshake only.** Municode's server presents a certificate only for a portal that exists. A made-up name
   fails the handshake in about 0.15 s and no web request is sent. One handshake at a time, 0.4 s apart, since every
   portal is on one server.
3. **The home page, through robots.txt**, as `open-navigator`, only for a name that passed. A 403, 429 or bot check
   stops the sweep.
4. **It's this government's.** The page is a Municode meetings list (a retired portal redirects to the city's own
   site and is turned down). The address was built from the place's own name and state, so that is the evidence.
   When another government in the state has the same name, the one with a population on record (the city, where a
   Wisconsin town of the same name surrounds it) gets the bare-name portal. A typed address (`watertowntown-wi`)
   competes only with places of that name and type. Otherwise the portal goes to the report for a person, never to
   a place. A first-word guess also needs the portal's client code to fit the whole name: its letters appear in
   order in the name (`KINGSPRT` in `kingsport`, not in `kingston`). The code alone proves nothing either way.
   Codes are cut to 10 letters (`CRESTHILL`, `WALTONCO`), some are nicknames (`HBOROUGHNJ` for Highlands) and one
   names the wrong state (`FRSTBRGMA` for Frostburg, Maryland).

A found portal is written to `bronze.bronze_jurisdiction_meeting_source` as `municode_meetings`, with `found_on =
'municode_sweep'`. The survey keeps those rows when it surveys the place again. Every place checked goes to
`data/cache/municode_sweep/checked.jsonl`, and a re-run skips those places.

**The sums (2026-12-17).** 38,823 governments are cities, towns or counties in `public.jurisdictions`. Leaving out
those already on another meeting vendor, 35,445 remain to check, with 108,500 guesses between them: about 17 hours at
0.4 s apart, plus 15 seconds for each portal found. Counties and cities of 1,000 people or more go first: 10,907
places, 31,687 guesses, about 5 hours.

**Checked against the portals we knew (2026-12-17).** Of the 77 Municode rows already in the warehouse, the sweep
guesses the address of 75 and accepts 73. It sends Calumet City, Illinois to the report, because Calumet Park shares
the name `calumet`, and turns down Urbana, Illinois, whose portal now redirects to the city's own site. The 2 not
guessed are a second Upper Marlboro portal (`uppermarlboro-committees`) and Madison, Alabama's portal, which the
survey had recorded against Madison, Missouri (#4439). That misfile is fixed: the survey rejects a vendor host that
encodes another state (a `-al.` portal never maps to Missouri), and
`python -m scrapers.discovery.repair_madison_al_municode --apply` re-keys the bronze meeting-source row and any
meetings already loaded from `madison-al.municodemeetings.com` onto Madison, Alabama.

**A retired portal, and a portal that refuses us (#4506).** The home page is read without following redirects. A
retired portal redirects to the government's own site (Sandpoint, Idaho: `sandpointidaho.gov/meetings`). It is
reported as retired, with the target in the report, and the target is never fetched. On 2026-12-17 that site's 403
was read as Municode refusing us, and the first national run stopped after 4,000 places. A portal that answers 403,
429 or a bot check stops only that portal, and its place stays unchecked. Three portals in a row stop the run.

**When the network fails.** A name the server turns down (a certificate error) means no portal. A timeout or a
refused or reset connection means we couldn't tell: that place is not recorded as checked, and 10 places in a row
like that stop the sweep, since a refusal means stop. A dry run records nothing either, so a later `--apply` run
checks the same places.

**First run, Tennessee (2026-12-17).** 405 places in 9 minutes (about 2,900 an hour). It found Kingsport
(`KINGSPRTTN`) and Bedford County. Reading Tennessee's three portals back to 2023 took 4 minutes and logged 557
meetings: Kingsport 310 (302 with an agenda, 175 with minutes), Bedford County 126 and Jefferson City 121.

```bash
python -m scrapers.discovery.municode_sweep --limit 50        # dry run: check 50 places, write nothing
python -m scrapers.discovery.municode_sweep --state TN --apply
python -m scrapers.discovery.municode_sweep --apply           # everything, resumable
python -m scrapers.discovery.municode_sweep --apply --include-other-vendors   # and places on other vendors (#4492)
```

**Places on another meeting vendor (#4492).** By default the sweep skips a government that already has Legistar,
Granicus, CivicClerk or another meeting vendor on record. Such a place can still keep a board, or its newer meetings,
on Municode Meetings (owner, 2026-12-17), so `--include-other-vendors` checks them too, after the rest. On
2026-12-17 that added 3,261 places and 9,703 guesses, about an hour and a half.

## PrimeGov (#5748)

`scrapers.platforms.primegov` reads a government's portal, `<tenant>.primegov.com`, from the public JSON list the portal
page itself uses. There is no sign-in.

```bash
# every known portal, written to bronze_platform_meeting
python -m scrapers.platforms.run --known-sources --platform primegov --since 2026-01-01 --apply
# one portal, dry run
python -m scrapers.platforms.run --primegov-tenant sanantonio --since 2026-01-01
```

**Requests.** `robots.txt`, `/api/v2/PublicPortal/ListUpcomingMeetings`, then
`/api/v2/PublicPortal/ListArchivedMeetings?year=<yyyy>` for each year from `--since` to this year.

**Document addresses** are the ones the portal's own script builds (`getHref` in
`/Scripts/Custom/Public/_Upcoming.js`). A file address redirects to a signed, short-lived link, so we store the portal
address, never the signed one.

| Document | Address |
|---|---|
| Has its own `link` | that link |
| File (`compileOutputType` 1 PDF, 2 Word) | `/Public/CompiledDocument?meetingTemplateId=<templateId>&compileOutputType=<type>` |
| HTML page (`compileOutputType` 3) | `/Portal/Meeting?meetingTemplateId=<templateId>` |
| No template | the same, with `compiledMeetingDocumentFileId=<document id>` |

**What is kept.**

- A document is an agenda or minutes only when its name says so. "Packet", "Final Actions" and a cancellation notice are
  neither. The PDF is preferred, else the HTML page; Word is left out. English comes before other languages, the whole
  agenda before a supplement, and other minutes before "Action Minutes".
- A video link is kept when the portal shows its video button. A Swagit `/events/<id>` address is a live-stream page,
  not a recording: it is kept in `raw.livePageUrl` and the meeting has no video.
- A meeting is marked cancelled (`raw.isCanceled`) when its title or a document name says so ("Cancelation" too).
- `body_name` stays empty: the list names a committee only by number.

**Rules.**

- PrimeGov's `robots.txt` is `Disallow: /` for every agent and names no search engine, so the search-engine exception
  above does not cover it. The owner allowed this read on 2026-12-30 (`AGENTS.md`, "PrimeGov meetings"): the public
  lists (`/api/v2/PublicPortal/List...`) and the agendas and minutes they link, as `open-navigator`, and nothing else on
  the portal. A Crawl-delay is still honoured.
- At least 2 seconds between requests, and PrimeGov portals are read one at a time, because they are one vendor's
  service.
- A 403, a 429, a bot check or a login page stops that portal (a 403 over the VPN first gets the client's one home-line
  retry, as for every vendor).
- `support.primegov.com` is the vendor's help site, which some government pages link. It is recorded `not_configured`
  and never requested.

**Checked 2026-12-30** (dry runs, meetings since 2026-01-01, 3 requests each):

| Portal | Meetings | With agenda | With minutes | With video | Seconds |
|---|---|---|---|---|---|
| San Antonio | 804 | 789 | 97 | 326 | 8 |
| Long Beach | 516 | 423 | 355 | 377 | 10 |
| Palo Alto | 245 | 193 | 167 | 177 | 10 |

An agenda address opened a PDF on San Antonio, Long Beach, Palo Alto, Cambridge and Brookhaven. The 2026 lists of San
Jose, Oakland, Miami-Dade and Santa Fe were empty. A full run over the 101 portals on record would take about 12 minutes
(estimated from the three above).

## PowerDMS (#538)

PowerDMS is a document store, not a meeting vendor. Tuscaloosa County, Alabama keeps its Commission agendas and minutes
there, back to 2005.

```bash
# one library, by key or URL
python -m scrapers.platforms.run --powerdms-site TuscaloosaAL --jurisdiction-id tuscaloosa_01125 --state-code AL \
  --since 2005-01-01 --apply
# every known library: the registered one, and those the survey found
python -m scrapers.platforms.run --known-sources --platform powerdms --apply
# then the documents' text
python -m scrapers.platforms.doctext --platform powerdms --min-interval 2
```

- **What is kept.** A document counts only when its name has one meeting date and its name or folder says agenda or minutes.
  Policies, forms and undated papers are dropped, and never fetched or stored. A dated paper that says neither is dropped too.
- **One meeting per body and date.** The body comes from the folder ("Commission Agendas and Minutes" gives "Commission").
  A second agenda or set of minutes on the same date, such as an amendment, gets its own row.
- **Where libraries come from.** The survey's `meeting_documents` links, once #4371 is merged and the survey has run
  again. Tuscaloosa County is registered by hand in
  `discover.REGISTERED_PORTALS`, because its website refuses the survey.
- **Whose library it is.** A library the survey found is read only when its own name is this government's, in the same state
  and of the same kind (county or city), since a city can link another agency's library.
- **Cost to PowerDMS.** One list request per library (two when the survey found it), then one request per document.

**Decision (owner, 2026-12-17).** PowerDMS's API terms say not to use undocumented APIs or keep permanent copies "unless
expressly permitted by the content owner or by applicable law". The owner decided that agendas and minutes of public
meetings, posted without a login, are plainly public records, and approved this read. Written approval is tracked in #4374.
Any answer is recorded here.

## A government's own agendas page (#4572)

The survey saved, for 3,781 governments with no meeting platform, the page on their own website that holds agendas and
minutes (`bronze.bronze_jurisdiction_page_link`, kind `agenda_page`, #4379; 8,074 pages in all, some governments have
several). Agendas are usually posted days ahead, so these pages are a source of upcoming meetings where there is no video.

```bash
# dry run: the 100 most populous pages, nothing written
python -m scrapers.platforms.own_site --limit 100
# a state or a kind of government, written to bronze_platform_meeting
python -m scrapers.platforms.own_site --states AL --types county --apply
# files back to a given day (default: a year ago)
python -m scrapers.platforms.own_site --since 2026-01-01 --apply
# then the words
python -m scrapers.platforms.doctext --platform own_website
```

- **What it reads.** Only the agendas page itself, one request per page. Two governments on one host fetch in turn, so a 403, 429 or bot check stops the host before
  the next request. The files are read later by `doctext` (`own_website` is one of
  its platforms). Which links are agenda or minutes files is `scrapers.discovery.page_links.agenda_file`, the rule the survey
  used to save the page: menu links, forms, templates, calendars, news stories, pictures and "in 10 minutes" are left out. A
  file with no date in its text or file name, or with a range of dates, is left out too.
- **One meeting per body and date.** `bronze_platform_meeting` has `platform = 'own_website'`, `portal` = the agendas page,
  `meeting_uid` = `<host>:<jurisdiction_id>:<YYYY-MM-DD>:<body-slug>` (host without `www.`; the government is in the id
  because a county's site can carry its towns' pages), the agenda and minutes on the same row, and
  `detail_url` = the page the file was listed on. A second paper of the same kind that day for the same body adds `:<n>`
  (an amended or revised paper is always the later one). The id does not depend on the order of the links. Two pages of one
  host are read together, so an agendas page and a minutes page fill one meeting.
- **Body.** From the link text, then the file name, then the page heading (`City Council`, `Planning Commission`, `Board of
  Commissioners`). A paper that names none has an empty body and the slug `meeting`. It never takes another paper's body:
  that would change its id once a second body's paper is posted, and the store keeps rows it has written.
- **Best first.** Governments are read by population, most people first. `--since` defaults to a year ago; a date more than 400
  days ahead is treated as a misread.
- **Rules.** The page is fetched by the survey's `Fetcher` (AGENTS.md, Scraping): `open-navigator` user agent, one request at a
  time per host and at least 2 seconds apart (more for a Crawl-delay), a government's own host skips robots Disallow, other hosts
  honour it, the one home-line retry over the VPN, no login, no bot-check bypass. A 403, 429 or bot check stops that host for
  the rest of the run. No browser is started unless `--browser` is given.
- **Rerun.** An upsert on `(platform, meeting_uid)`: new files are added, nothing is duplicated, so it can run weekly.

### Timed sample (2026-12-18, dry run, 16 governments at once)

100 pages of the 55 most populous governments: 86 read, 14 failed (4 read errors, 3 connect timeouts, 3 server
disconnects, 4 connect errors; none blocked), 33 governments gave meetings, 19 had no file dated in the last year, 4 errored.
1,018 meetings: 558 with an agenda file, 619 with a minutes file, 5 dated today or later. Elapsed 411 s, 4.1 s a page and 7.5 s
a government. At that speed all 8,074 pages take about 9.2 hours (3,781 governments, about 7.9 hours). Log:
`rebuild_logs/own-site-4572/`.

## Finding meeting pages on unread government websites (#4446)

About 19,000 cities, towns and counties have a `website_url` in `public.jurisdictions` but no row yet in
`public.jurisdiction_meeting_source`. `scrapers.meeting_pages.find` walks those websites, biggest population first
(nulls last), looking for agendas, minutes, meeting calendars, iCal feeds, and known meeting platform links.

```bash
# dry run: 100 most populous unread websites, prints structured JSON report (writes nothing)
python -m scrapers.meeting_pages.find --limit 100
# filter by state(s), 8 different hosts at once
python -m scrapers.meeting_pages.find --states AL TN --hosts-at-once 8
# write discovered rows to bronze.bronze_meeting_page_found
python -m scrapers.meeting_pages.find --limit 100 --apply
```

- **How it walks a site.** Starts at `website_url` and follows same-host links whose anchor text or URL mentions
  `agenda`, `minutes`, `meeting`, `calendar`, `council`, `commission`, `board`, `hearing`, or `ical`/`.ics` (at most
  `--max-pages 25` pages per site, prioritizing stronger keywords first). Duration phrases like "in 10 minutes" and
  binary assets are skipped.
- **What it records (`bronze.bronze_meeting_page_found`).** Primary key `(jurisdiction_id, url)` with columns `kind`
  (`platform` | `agenda_list` | `minutes_list` | `calendar` | `ical`), `platform`, `found_on`, and `found_at`.
  Precedence on a single URL is `platform` > `ical` > `agenda_list` > `minutes_list` > `calendar`.
  Known platform links come from `scrapers.discovery.meeting_source_fingerprints.classify_url`,
  `scrapers.discovery.platform_detector.detect_platform` (excluding loose generic same-host paths), plus PowerDMS and
  Town Hall Streams.
- **Politeness (`AGENTS.md`, Scraping).** Sends the shared `open-navigator` `User-Agent` from `core_lib.http`.
  Keeps one request at a time per host, at least `--min-interval 2.0` seconds apart, across up to
  `--hosts-at-once 8` hosts concurrently. Reads `robots.txt` once per origin: larger `Crawl-delay` values are honoured
  everywhere; `Disallow` rules are respected on non-government hosts and do not block `.gov`, `.mil`, or state/local
  `.us` sites. Stops immediately for a host on HTTP `403`, HTTP `429`, a bot-check page, or a login wall. Never logs
  in and never bypasses bot checks.
- **Report.** Emits structured JSON to stdout with `sites_read`, `sites_with_meeting_page`, `counts_by_kind`,
  `counts_by_platform`, `hosts_skipped` (by reason), `elapsed_seconds`, `sites_per_hour`, `remaining_sites`, and
  `projected_days_left` for the remaining total. dbt staging/mart wiring waits for the timed 100-site sample.

## Public Google Drive folders (#4573)

The #4379 re-read (2026-12-18) found 474 governments across 40 states that link agendas or minutes to a Google Drive
folder or file (`bronze.bronze_jurisdiction_page_link`, kind `meeting_documents`, host `drive.google.com`). A Drive
folder page is rendered in the browser, so the HTML survey cannot list its files.

```bash
# dry run: read 20 linked public folders, write nothing to bronze
python -m scrapers.platforms.google_drive --limit 20
# write meetings to bronze.bronze_platform_meeting
python -m scrapers.platforms.google_drive --limit 20 --apply
# keep only files dated on or after a given day
python -m scrapers.platforms.google_drive --limit 20 --since 2026-01-01 --apply
```

- **Auth and read-only scope.** Uses `GOOGLE_DRIVE_API_KEY` from the environment or `.env` (never hardcoded, never
  committed, never logged, sent via the `X-Goog-Api-Key` header and redacted from any error detail). No sign-in is used.
  This reader is strictly read-only against governments' public folders and never writes to Google Drive.
- **Source folders.** Reads only folders from `bronze.bronze_jurisdiction_page_link` where `kind = 'meeting_documents'`
  and the host is `drive.google.com` (`/drive/folders/<id>`, `/drive/u/0/folders/<id>`, `/drive/mobile/folders/<id>`,
  `/open?id=<id>`, `/folderview?id=<id>`, `/embeddedfolderview?id=<id>`). Single-file links (`/file/d/<id>`) are skipped
  and counted. Folder IDs are never guessed.
- **What is kept.** Calls Drive API v3 `files.list` (paginated, one request at a time, default 1.0 s spacing, `open-navigator`
  user agent). Subfolders are skipped and counted rather than recursed into. A file is kept only when its name mentions
  `agenda` or `minutes` (case-insensitive; time expressions like "10 minutes" are ignored) and carries a single parseable
  meeting date (`YYYY-MM-DD`, `MM-DD-YYYY`, `MM.DD.YYYY`, `Month D, YYYY`, and compact 8-digit stamps). Date ranges,
  undated files, and dates more than 400 days ahead are dropped.
- **Bronze rows.** Compatible with `scrapers.platforms.store` (`bronze.bronze_platform_meeting` and
  `bronze.bronze_platform_portal`): `platform = 'google_drive'`, `portal = 'drive.google.com/drive/folders/<folder_id>'`,
  `meeting_uid = '<folder_id>:<YYYY-MM-DD>:<body-slug>'` (adding `:<file_id>` only when a second file of the same kind
  shares the same body and date), `detail_url` = the folder URL, and `agenda_url` / `minutes_url` = the file's
  `webViewLink` (or canonical `/file/d/<id>/view` link).
- **Access denials and rate limits.** A folder returning HTTP 401, 403 (folder access denied), or 404, or an HTML sign-in
  wall, is skipped and counted (`access_denied` or `not_found`). HTTP 429 or a quota/API-key error (`rateLimitExceeded`,
  `userRateLimitExceeded`, `dailyLimitExceeded`, `quotaExceeded`, `keyInvalid`, `accessNotConfigured`, `ipRefererBlocked`)
  stops the run cleanly without retrying harder (`AGENTS.md`, Scraping).

**Status / pending live measurement.** The reader and offline unit tests are implemented, but the 20-folder live quota
and cost measurement (and checking whether nested year subfolders are common across real folders) still awaits
`GOOGLE_DRIVE_API_KEY`. Wiring `google_drive` into `scrapers.platforms.doctext.PLATFORMS` and downstream dbt staging/mart
models follows once that live sample confirms quota, access rates, and direct download/export behavior.

## ParentSquare (#4574)

The #4379 re-read (2026-12-18) found 274 governments, nearly all school districts, in 29 states that link board agendas
or minutes to ParentSquare (`parentsquare.com`). ParentSquare is a K–12 school messaging and communication platform, not
a dedicated public meeting vendor.

**Decision (recommended, 2026-12-18): link-only.** Fetch nothing from `parentsquare.com` and build no ParentSquare
reader. Show the district's agendas page link from `bronze.bronze_jurisdiction_page_link` on its place page (no new
table). Any change to read public board agenda/minutes files automatically requires explicit owner approval first (and
an `AGENTS.md` exception, plus confirmation that only public no-sign-in agendas/minutes are read and never messages,
posts, directories, or anything naming a student).

**Owner decision (2026-12-18, #4681): read the public files.** The owner chose to read, in place of link-only. `AGENTS.md`
now has a ParentSquare exception: only the agenda and minutes files of a school board's public meetings on
`files.smartsites.parentsquare.com` (2,346 linked files for 274 places on 2026-12-18), opened from a link on the
district's own public page, with no sign-in, one request at a time and identified as `open-navigator`. Nothing else on
ParentSquare is fetched: no messages, posts, feeds, groups or directories. That file host's robots.txt (checked
2026-12-18) has `User-agent: *` / `Disallow: /` and admits only `Googlebot-Image`; as with Granicus, that does not stop
this read, and a 403 or 429 still does. A student named in a file is never named, quoted or tagged in served data. A no
from the district or ParentSquare stops the read. The link-only recommendation and the checks behind it stay below as
the record of what was weighed.

### Implementation (`scrapers.platforms.parentsquare`, #4574, 2026-12-19)

- CLI: `python -m scrapers.platforms.parentsquare [--limit N] [--since 2025-01-01] [--apply]` (dry-run by default).
- Reads already-discovered links from `bronze.bronze_jurisdiction_page_link` (`kind = 'meeting_documents'` only; never
  crawls `www.parentsquare.com` or `parentsquare.com`), enforces exact host `files.smartsites.parentsquare.com`,
  `https://` only, PDF extension only, no query string, explicit `agenda` or `minutes` filename (rejecting student,
  directory, roster, handbook, photo, newsletter, menu, feed, message, and ambiguous files), and exactly one
  unambiguous meeting date.
- Groups files by `(jurisdiction_id, site_id, meeting_date)` into `bronze.bronze_platform_meeting` with
  `platform = 'parentsquare'`, registered in `doctext.PLATFORMS`, `stg_platform_meetings` / `event_meeting_document`
  `accepted_values`, `event_meeting_document.odcs.yaml`, and `place_platform_meeting.sql`.
- Dry-run on local warehouse (`--since 2025-01-01`, 2026-12-19): `2,345` candidate rows -> **`122` districts, `542`
  meetings, `564` files kept** (`skipped_date: 761`, `skipped_filename_kind: 489`, `skipped_before_since: 410`,
  `skipped_url: 121`).

### What was checked (2026-12-18)

Fetched politely with the `open-navigator/1.0 (https://github.com/getcommunityone/open-navigator)` user agent, single
sequential requests, no login and no bypass:

| URL | Status / date | Notes |
|---|---|---|
| `https://www.parentsquare.com/robots.txt` | HTTP 200 (`Last-Modified: Fri, 18 Dec 2026 18:35:48 GMT`) | Disallows `User-agent: *` from `/feeds/`, `/schools/`, `/groups/`, and other core paths; no `Crawl-delay` |
| `https://www.parentsquare.com/terms/` | HTTP 200 (`Last Updated: March 26, 2026`) | Terms of Use restrict copying/sharing public or private pages without consent and prohibit harvesting info about others |
| `https://www.parentsquare.com/privacy/` | HTTP 200 | Confirms FERPA/COPPA scope, student/school IDs, grades, attendance, directories, and message contents |
| `https://www.parentsquare.com/agreement/` | HTTP 200 (`Last Updated: March 26, 2026`) | Confirms District retains ownership of District Data; Section 2.8 covers COPPA/FERPA; Section 2.9 restricts copying Subscription Services |
| `https://www.parentsquare.com/terms/smart-sites/` | HTTP 200 (`Last Updated: February 10, 2025`) | No automated-access exception for public websites |

### `robots.txt` (checked 2026-12-18)

Source: `https://www.parentsquare.com/robots.txt`

```text
 User-agent: *
 Disallow: /feeds/
 Disallow: /schools/
 Disallow: /groups/
 Disallow: /polls/
 Disallow: /links/
 Disallow: /pledges/
 Disallow: /sections/
 Disallow: /grades/
 Disallow: /polls/
 Disallow: /users/
 Disallow: /comments/
 Disallow: /wish_list_items/
```

The file also adds `User-agent: facebookexternalhit` with `Allow: /feeds/` (noting in a comment that this is for
Facebook post-sharing previews) while keeping the same `Disallow` list for all other paths listed above. No
`Crawl-delay` is set.

### Relevant clauses, quoted verbatim (checked 2026-12-18)

**Terms of Use** (`https://www.parentsquare.com/terms/`, Last Updated: March 26, 2026). The Terms do not contain the
literal words "scrape", "crawler", "bot", or "automated access", and their introductory paragraph frames the Terms as
"part of a legal agreement between ParentSquare, Inc. (“ParentSquare”) and your school, district, or other organization
(your “District”)". Under **Use of ParentSquare Services**, they state that users may not:

> "Copy, reproduce, or otherwise share any text, photos, videos, images, contacts, or any other information on a public or password-protected ParentSquare page, without prior express written consent of the owner and in any way that violates anybody’s rights."

> "Harvest or otherwise collect information about others, including email addresses, without their consent."

> "Download any file posted by another user of the Subscription Services that you know, or reasonably should know, cannot be legally distributed in such manner."

Also under **Use of ParentSquare Services**:

> "Materials uploaded to the Subscription Services may be subject to posted limitations on usage, reproduction, and/or dissemination. You are responsible for adhering to such limitations if you download the materials."

Under **No Unlawful or Prohibited Use**:

> "As a condition of your use of the Subscription Services, you warrant to ParentSquare that you will not use the Subscription Services for any purpose that is unlawful or prohibited by these Terms of Use. You may not use the Subscription Services in any manner which could damage, disable, overburden, or impair our services or systems, or interfere with any other party’s use and enjoyment of the Subscription Services."

Under **Materials Provided to ParentSquare or Posted on Any ParentSquare Website**:

> "ParentSquare does not claim ownership of the materials you provide to ParentSquare (including feedback and suggestions) or post, upload, input, or submit to any of the Subscription Services (collectively, “Submissions”). You retain ownership of your Submissions."

**Privacy Policy** (`https://www.parentsquare.com/privacy/`):

Under **4. How We Use Your Information**:

> "We use your data to provide the services and follow the rules set by FERPA (the Family Educational Rights and Privacy Act)."

Under **7. Children’s Privacy (COPPA)**:

> "ParentSquare follows COPPA (the Children’s Online Privacy Protection Act)."

Under **8. Visibility & Security**:

> "Directories: Your name and contact info may be visible to other parents in a school directory, depending on your District’s settings."

> "Social Media: If your District shares posts to social media or a District website, those photos/posts become public and are no longer covered by this Privacy Policy."

Under **2. Information We Collect**, Subscription Services collect: `Identifiers` ("student and school IDs"),
`Education Info` ("Grades, courses, attendance, teachers, group memberships, and extracurricular activities"), and
`Sensitive Info` ("Health information, account logins and the content of certain messages sent via the Subscription
Services").

**School Agreement** (`https://www.parentsquare.com/agreement/`, Last Updated: March 26, 2026):

Section **2.8 Compliance with Applicable Laws** confirms districts warrant compliance with COPPA and FERPA. Section
**2.9 Other Restrictions** states:

> "District may not ... (c) attempt to gain unauthorized access to the Subscription Services or their related systems or networks, (d) permit direct or indirect access to or use of the Subscription Services in a way that circumvents a contractual usage limit, or bypass or breach any security device or protection included in the Subscription Services, (e) copy the Subscription Services or any part, feature, function, or user interface thereof"

Section **4.1 Ownership** states:

> "(a) District retains all right, title, and interest, including all related intellectual property rights, in and to District Data"

**Service-Specific Terms for Smart Sites** (`https://www.parentsquare.com/terms/smart-sites/`, Last Updated: February 10,
2025), Section **3. Ownership**:

> "As between the parties, (a) District retains all right, title and interest, including all related intellectual property rights, in and to District Data, including District’s name, logo and brand features, and (b) ParentSquare retains all right, title and interest, including all related intellectual property rights, in and to Smart Sites and the Website, excluding any District Data included therein."

### Why link-only

1. **`robots.txt` blocks core paths.** `User-agent: *` is disallowed from `/feeds/`, `/schools/`, `/groups/`, `/links/`,
   and other school/district paths (`facebookexternalhit` alone is allowed under `/feeds/`).
2. **Terms are restrictive and ambiguous for third-party automated access.** Even though "scraping" is not named
   explicitly and districts own their Submissions/District Data, the Terms restrict copying, reproducing, or sharing any
   information on a **"public or password-protected ParentSquare page, without prior express written consent of the owner
   and in any way that violates anybody’s rights"**, and prohibit harvesting information about others. Per `AGENTS.md`
   (Scraping), where terms restrict or are unclear about automated collection, we cite or link instead of scraping.
3. **Not on the `AGENTS.md` public meeting platform exception list.** Unlike Granicus, Legistar, BoardDocs, or PowerDMS
   (#538), ParentSquare is not covered by the vendor `robots.txt` exception.
4. **FERPA/COPPA and minor-privacy risk (`AGENTS.md`, Minors and students).** ParentSquare is a K–12 messaging service
   holding student records, directories, and classroom communications. We never name, quote, or tag a child or student.
   Linking out avoids accidentally pulling adjacent posts or files containing student information.

## BoardBook and eBoard (#4575)

The #4379 re-read found school districts posting board agendas on BoardBook (`meetings.boardbook.org`, 119
governments) and eBoard (`eboardsolutions.com`, 50). The owner added both to the `AGENTS.md` public meeting platforms
on 2026-12-18 (#4681).

- **BoardBook (`scrapers.platforms.boardbook`, `platform = 'boardbook'`):** reads the public HTML table at
  `https://meetings.boardbook.org/Public/Organization/<org_id>` (one request per district). Strictly respects
  `robots.txt`: links only `/Public/Agenda/<org>?meeting=<id>`, `/Public/Minutes/<org>?meeting=<id>`, and
  `/Public/PublicNotice/<org>?meeting=<id>`, and never emits or requests disallowed paths (`/Public/DownloadAgenda/`,
  `/Public/DownloadMinutes/`, `/Public/FileViewer/`, `/Documents/`, `/Public/Book/`, `/Public/Projector/`, `/Search/`).
  Manual run: `python -m scrapers.platforms.run --boardbook-org <org_id> --apply` or `--known-sources --platform boardbook`.
- **eBoard / Simbli (`scrapers.platforms.eboard`, `platform = 'eboard'`):** reads the public HTML table at
  `https://simbli.eboardsolutions.com/SB_Meetings/SB_MeetingListing.aspx?S=<site_id>` (one request per district). Keeps
  only published public meetings (`ViewMeeting` status `"1"`), linking `ViewMeeting.aspx?S=<site_id>&MID=<meeting_id>`
  as the agenda/detail URL and appending `&T=1` for `minutes_url` only when `ViewMinutes` reports `PUBLISHED`.
  Manual run: `python -m scrapers.platforms.run --eboard-site <site_id> --apply` or `--known-sources --platform eboard`.
- Both platforms are registered in `doctext.PLATFORMS`, `discover.load_survey_rows` (`bronze_jurisdiction_page_link`
  where `kind = 'meeting_documents'`, excluding eBoard `/SB_ePolicy/` and `/Policy/` paths), `run.py`,
  `stg_platform_meetings` / `event_meeting_document` `accepted_values`, and `place_platform_meeting` labels.
- **Privacy:** collects public board meeting metadata and public agenda/minutes/notice URLs only — never closed-session
  files, student directories, or minor/student names. Requests run politely through `PoliteClient` (one request at a
  time per host, honest user agent, immediate stop on 403/429/bot check).

## Governments that post meetings only on Facebook (#538)

Tuscaloosa County's only meeting video is on its own Facebook page, and Brookwood, Alabama has no meetings page at all, only
Facebook and Instagram.

- **No crawler reads Facebook.** Posts aren't collected.
- A government's own Facebook page is an official source of its meeting video. A person can save one public video at a time
  with `ingestion.manual_recording.facebook` (`AGENTS.md`, #3465, #3510).
- A private group, and a resident's, campaign or news post, is never a source, even when it shows the meeting.
- Where Facebook is all there is, the site shows no recording rather than a guess.

## Videos with no captions: VidNavigator, with speakers

Some platforms host the video and no captions (CivicClerk, for example). VidNavigator, our sponsor, reads the city's own
video link and returns the words with speaker letters, so nothing is downloaded here
([#5890](https://github.com/getcommunityone/open-navigator/issues/5890)). One credit covers 3 hours of video, speakers
included. Credits are paid compute: a run needs the owner's yes and a cap.

```bash
python -m scrapers.platforms.vidnavigator_transcripts --portal stockbridgega.portal.civicclerk.com \
  --body "City Council" --cap-credits 40 --out data/cache/vidnavigator_platform/stockbridge
```

That lists what it would do. Add `--apply` to spend credits and load the rows.

- **Left out:** meetings that already have captions, and meetings archive.org already gives us a transcript for (same
  town, same day). Newest meetings go first, three at a time.
- **Never paid twice:** each answer, and the id of each job in progress, is kept in the `--out` folder. The same command
  carries on a run that stopped. VidNavigator deletes an answer one hour after it finishes, so carry on within the hour.
- **Rows:** `bronze.bronze_platform_meeting_caption` with `caption_source` `vidnavigator`. Speakers are letters (`A`, `B`),
  never names, and the same letter in two meetings is not the same person. VidNavigator designs this for up to 8 speakers,
  so in a crowded meeting two people may share a letter.
- **Uploaded files get no speaker letters**, by VidNavigator's own docs. Only a link does.

## Names for the voices (#5903)

The transcripts above label voices "A", "B", "C". This step names them with free rules; no model is called.

```bash
# the agendas' words first, then the names: count only, then save
python -m scrapers.platforms.doctext --platform civicclerk --jurisdiction-id stockbridge_1373704 --min-interval 2
python -m llm.platform_speakers.run --portal stockbridgega.portal.civicclerk.com
python -m llm.platform_speakers.run --portal stockbridgega.portal.civicclerk.com --apply
```

1. **Who sat that day.** Many agendas print the council, manager, clerk and attorney on their first page.
   `agenda_officials` reads that list into `bronze.bronze_platform_meeting_official`. It is dated by its meeting, so a
   member who has left is still named in last year's meetings. Fewer than three people is not a list, and a vacant seat
   gives nobody.
2. **Which voice is whose.** The rules written for Open Publica (#2968) read all of a town's meetings together: what a
   voice says about itself, what the chair calls them, and the roll call. The result goes to
   `bronze.bronze_platform_speaker_name`.
3. **What may be shown.** `platform_meeting_speaker` holds the display form only:
   - on that meeting's own agenda: the full name and title;
   - anyone else: "First L.";
   - a surname alone, a student, a school body's meeting, or a voice nothing points to: no name.

Run it again when more of a town's transcripts arrive, because each meeting helps name the others. A name a later run no
longer stands behind stays in bronze with `is_current = false`.

**Checked by hand (31 December 2026):** the first 10 Stockbridge meetings, 271 voices. Each name shown was read against the
words around it in the transcript, not against the sound. All 18 officials were right, and 42 of 44 residents. Both mistakes
came from the transcript mishearing a name: one last initial and one first name.

**Before a page shows words beside these names:** some people talk about their own health in a meeting. A name must not sit
beside such words (`AGENTS.md`, "Privacy and data ethics"), so that page needs its own rule for it first.

## Swagit: bare host versus view page (#5113)

A bare Swagit address (`https://<city>.new.swagit.com/`) can answer with a demo listing from 2014. The source survey now keeps the
`/views/<id>` address when the government's site links one, and the reader, given a bare host that links view pages, reads those
views and not the home listing. Tests: `test_platforms.py` (`*_5113`). Rows already stored from the demo listing are removed
by the owner's data cleanup, not by this change.

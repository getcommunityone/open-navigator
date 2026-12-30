---
title: How big our data is and where it should live
sidebar_label: Data size and storage
description: Measured sizes of the warehouse, files, audio and backups, how fast they grow, what each storage option costs, and the recommended home for each kind of data.
---

# How big our data is and where it should live

Issue: [#4159](https://github.com/getcommunityone/open-navigator/issues/4159). Measured on 2026-12-16. Each figure says
whether it was **measured** or **estimated**. "GB" from Postgres and disk tools is 1,024-based; storage vendors bill in
1,000-based GB, a difference of about 7% that doesn't change any choice here.

## In short

- The warehouse is **238 GB**. It stays on the local machine, where storing it costs nothing extra.
- The live site needs only the tables it reads: about 2.3 GB, plus transcript search when we add it.
- **Search stays in Postgres.** All 357,000 transcripts with their search index would add about 22 GB, or about $9 a
  month. A separate search service starts at about $74 a month.
- **Audio goes to Azure's Cold tier**: about $7 a month for each year's worth of meetings at today's volume.
- **Raw downloads and backups go to Google Drive**, which we already have and which has terabytes free.
- **The two risks are the disk and the backup.** The drive holding the warehouse has 26 GB free, and the newest finished
  full backup is from 2026-12-02. Since 2026-12-30 a [nightly copy](../deployment/backups.md#the-nightly-copy-of-the-warehouse)
  sends every table dbt can't make again to Google Drive, a part each night (#5464).

## What we hold today (measured)

| Where | Size | What it is |
|---|---|---|
| Local Postgres, `open_navigator` | 238 GB | The warehouse |
| Local Postgres, `openstates` | 16 GB | Source copy of state bills |
| `data/cache` | 66 GB | Downloads and AI outputs (28 GB is `gemini_transcript_policy`) |
| `data/thumbnails` | 4 GB | Video thumbnails |
| Google Drive, both accounts | 144 GB and 274 GB | Backups and cold files. The 144 GB recovery folder is in both |
| Azure Blob Storage, `meeting-audio` | 0.23 GB | 13 audio files. The large download has not landed yet |

### The warehouse by kind of data

| Kind | Total | Raw (`bronze`) | Build steps (`staging`, `intermediate`) | Finished (`gold`) |
|---|---|---|---|---|
| Nonprofits and grants | 101 GB | 23 GB | 34 GB | 44 GB |
| Meetings, transcripts and topics | 82 GB | 29 GB | 3.5 GB | 47 GB |
| Places, addresses and census | 18 GB | 16 GB | 1.2 GB | 0.6 GB |
| People and officials | 13 GB | 0.3 GB | 6 GB | 6.4 GB |
| Campaign money | 11 GB | 11 GB | under 0.1 GB | under 0.1 GB |
| State bills | 9 GB | 2.4 GB | 3.1 GB | 3.1 GB |
| Other | 6 GB | 3 GB | 0.1 GB | 0.8 GB |

Tables are sorted into kinds by their names, so a few may sit in the wrong row. Totals include
scratch tables, so they can be larger than the three columns added up.

Two groups take more than half of it:

- **Nonprofit officers and pay: 70 GB** for about 39 million rows, held in six tables that follow one another: raw,
  two staging tables, one intermediate table, the pay table and the person-to-organization table.
- **Transcripts: 61 GB** in four tables: `event_documents` (26 GB, the one search reads), `events_text_search` (12 GB),
  `bronze_event_youtube_transcript` (13 GB) and `bronze_openpublica_transcript` (10 GB).

### What can't be downloaded again

Paid AI reads, Jev answers, earlier AI extractions and hand-entered lookups are **about 1.4 GB** in 37 `bronze` tables,
matched by name. Nearly everything else can be fetched or rebuilt, though it can take days. The app's own tables
(accounts, readers' answers) are covered in [Backups](../deployment/backups.md).

## Size per meeting

| Item | Per meeting | Basis |
|---|---|---|
| Transcript text, uncompressed | 65 KB | Measured on 1,183 meetings |
| Transcript text, compressed in a file (zstd) | 19 KB | Measured on the same meetings |
| All four transcript tables together | about 180 KB | 61 GB over 356,679 meetings |
| Text plus search index, one copy | about 62 KB | Measured: 31 KB text, 24 KB search words, 7 KB index |
| Audio, Opus 24 kbps mono | about 21 MB | [Size test](./azure-services.md#audio-size-measured-3898): only 18 videos with a known length |

## Growth (estimated)

Meeting counts come from the December 2026 cost plan: 2026 scaled to a full year, and an upper case of 500,000. The
transcript rows count only meetings with captions (70,600 and 383,000).

| Added each year | Today's pace, 92,000 meetings | Upper case, 500,000 meetings |
|---|---|---|
| Transcripts in the warehouse, stored as now | 13 GB | 70 GB |
| Transcript text and search index, one copy | 4.4 GB | 24 GB |
| Audio | 1.9 TB | 10.5 TB |

Audio is about 99% of future growth, and the cheapest per GB to keep. Nonprofit, census and campaign data change
when a new yearly file is loaded, not with meetings.

A backfill is different from a normal year: 169,535 transcripts were added in the first half of December 2026 alone.

## What storage costs

| Option | Per GB a month | 238 GB warehouse a month | Good for |
|---|---|---|---|
| Local disk | $0 | $0 | Building and exploring |
| Google Drive, already paid for | $0 extra | $0 extra | Backups and raw files. Not searchable |
| Azure Blob, Cold | $0.0036, plus $0.03 per GB read | about $0.20 as compressed files | Audio and files rarely read |
| Azure Blob, Cool | $0.0152, plus $0.01 per GB read | about $0.70 as compressed files | Files read now and then |
| Azure Blob, Hot | $0.0208 | about $0.90 as compressed files | Files the site loads, such as captions |
| Azure Postgres (Flexible Server) | $0.115 | $27, plus about $99 for a small always-on server (B2ms) | A shared warehouse, if we need one |
| Databricks Lakebase | $0.39 | $93, plus $0.111 per compute unit-hour while awake | The live site's tables only |
| Azure AI Search, Basic | priced per server | from about $74, always on | Not needed yet |

- **Azure prices:** Azure's public price list (`prices.azure.com`), East US, read 2026-12-16. Monthly server figures use
  730 hours.
- **Lakebase prices:** recorded 2026-12-07 in [Production database](../deployment/lakebase-production.md), not checked
  again.
- **Compressed files** assume about 45 GB for the whole warehouse. That is an estimate: the full backup of 2 December
  was 34 GB compressed, before most of the new transcripts.

## Where each kind should live

| Data | Home | Why |
|---|---|---|
| Warehouse (`bronze` to `gold`) | Local Postgres | It is rebuilt all day. On Lakebase, storage alone would be $93 a month |
| Tables the site reads | Lakebase | Small, fast, and asleep when nobody visits. Never copy all of `gold` |
| Transcript search | Postgres full-text search on Lakebase, one copy | Same database as the site's filters by place, date and topic |
| Timed captions | Static files, one per video ([#496](https://github.com/getcommunityone/open-navigator/issues/496)) | Read one meeting at a time, never searched |
| Meeting audio | Azure Blob, Cool for 30 days and then Cold | Written once and rarely read |
| Raw downloads (census, campaign money, 990 files) | Google Drive, compressed, with a local copy only while loading | Can be fetched again and is rarely opened |
| Full backups | Google Drive, checked on the server, copied every night (#5464) | Off the machine, at no extra cost |
| Paid AI answers | Local Postgres, plus a small frequent backup | Small, and would cost money to make again |

### Search: how much to publish

| Transcripts published | Meetings | Size | Lakebase storage a month |
|---|---|---|---|
| 2025 and 2026 | 116,524 | about 7 GB | about $3 |
| All years | 356,679 | about 22 GB | about $9 |

Sizes are one copy of the text with its search index, without timed captions. Compute while people search is extra and
has not been measured. Start with 2025 and 2026, measure the speed, and then add older years.

Look at a separate search service only if Postgres search is too slow after that, or if we need search by meaning
rather than by words. Storage for search by meaning isn't in these figures.

## Space we could free

Nothing here has been deleted. Each item needs its own check first.

| Item | Size | What would be lost |
|---|---|---|
| Linked git worktrees (352 folders) | 80 GB | Unsaved or unmerged work, so each needs the checks in `AGENTS.md` |
| Unused Docker images and build cache | 26 GB | Only time, to download or build again |
| Officer build-step tables (`stg_990_officers`, `stg_990_officers__person`, `int_990_officers__org_linked`) | 27 GB | They are rebuilt from raw; making them temporary needs dbt work |
| `events_text_search` | 12 GB | A second copy of the text, which feeds `event_documents`. A plain view was tested and was too slow ([#2512](https://github.com/getcommunityone/open-navigator/issues/2512)), so it needs another design |
| Python package cache (`uv`) | 13 GB | Only time. Installed environments may share these files, so less may come back |
| Scratch schemas and `_old_` tables | 8 GB | Other sessions' working copies, some made today |
| Indexes with no recorded use (513) | 4.6 GB | Some may be used rarely. Postgres has no date for when counting began |

**Deleting files doesn't free the Windows drive by itself.** The Linux disk is one file (589 GB) that grows and doesn't
shrink. After a cleanup it has to be compacted, with Linux shut down.

## Moving cold files to Google Drive

On 2026-11-27 an agent moved four folders of `data/cache` to Drive through the Windows Drive mount, looked only at the
mount's own listing, and deleted the local copies. The mount showed full sizes, but most files had never been uploaded, so
LocalView and an OpenStates dump were lost ([#1620](https://github.com/getcommunityone/open-navigator/issues/1620)). Move
files this way instead. `data/cache` is never deleted; only a file with a checked copy may leave, and only when the owner
has asked for the space.

1. **Copy with `rclone`**, never through the `G:` or `I:` mount. First check which account the remote signs in to
   (`rclone about` and the account's email). Cold files go to
   `gdrive-work:open-navigator-backups/data-cache-cold/<folder>`, which stays private.
2. **Compare with the server, file by file.** `rclone check <local folder> <remote folder> --one-way` compares each file's
   MD5 with the one Google holds. Every file must match. A listing, a size or a file count alone is not enough.
3. **Only then remove the local files that matched**, and leave the rest.
4. **Leave a `MOVED_TO_GOOGLE_DRIVE.txt` in the folder** with the date, the account, the Drive path, the check's result,
   the file names and the `rclone copy` command that brings them back.

Where the folders from that move stand (Drive server read on 2026-12-21):

| Folder | On the Drive server | Here, or how to get it back |
|---|---|---|
| `fec_data` | 202 files, 21.7 GB, every file its notes name | 8.7 GB unpacked is still local |
| `openstates` | 2 files, 10.1 GB (December 2026 dump) | restored into the local `openstates` database |
| `nccs` | 3 files, 1.3 GB | 1.4 GB is local too |
| `tpc` | the 325 MB zip | downloaded again on 2026-12-02; unpacked files are local |
| `localview` | nothing | version 27 is loaded in the warehouse (#2500); the archives are on Harvard Dataverse, `doi:10.7910/DVN/NJTBEM` |

## Order of work

1. Back up the 1.4 GB that can't be downloaded again, then make a new full backup. Stream both straight to Drive,
   because the local drive can't hold a copy.
2. Free space: finished worktrees and Docker first, then compact the disk file.
3. Publish 2025 and 2026 transcript search, and move captions to files (#496).
4. Cut the repeated transcript and officer tables.

## Measure again

```sql
-- size by schema
select n.nspname, pg_size_pretty(sum(pg_total_relation_size(c.oid)))
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind in ('r', 'm') group by 1 order by sum(pg_total_relation_size(c.oid)) desc;

-- the largest tables
select c.oid::regclass, pg_size_pretty(pg_total_relation_size(c.oid)), c.reltuples::bigint
from pg_class c where c.relkind in ('r', 'm') order by pg_total_relation_size(c.oid) desc limit 40;
```

```bash
du -xh --max-depth=1 data/cache | sort -rh | head -20
powershell.exe -NoProfile -Command "Get-PSDrive C"   # real free space; df inside Linux overstates it
```

## Not measured

- What the live database holds today. The 2.3 GB is the publish list's estimate from 2026-12-07.
- Search speed on Lakebase, and its compute cost with real visitors.
- Storage on Hugging Face, and inside the Databricks workspace beyond its 2 GB system account.

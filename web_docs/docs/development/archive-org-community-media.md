---
title: archive.org community_media meetings and captions
description: How we list towns' own meeting recordings on archive.org, rank them by our topics and civic questions, and read their caption files, with the order and the request rules.
---

# archive.org community_media meetings and captions

Source: the `community_media` collection on archive.org, about 758,766 meeting items that towns and their community
TV stations upload (title, creator, date, addeddate). Many have a caption or transcript file next to the video. Issue
[#4754](https://github.com/getcommunityone/open-navigator/issues/4754); the owner's order is in its 2026-12-19 comment.
This page covers the first slice: bronze tables, the uploader-to-place seed and the reader. Site marts come later.

## What is stored

| Table | One row per | Holds |
| --- | --- | --- |
| `bronze.bronze_archive_org_meeting_item` | archive.org identifier | title, creator (uploader), meeting date, addeddate, description and subjects, `priority_class`, matched questions and topics, `has_caption`, `caption_file` |
| `bronze.bronze_archive_org_transcript` | identifier (FK to the item) | caption format (srt, vtt, txt), the gzipped file, source URL |
| seed `archive_org_uploader_jurisdiction` | creator | the jurisdiction the uploader is, how it was matched, and `reviewed` (false until a person checks it) |

The tables come from migration `packages/hosting/scripts/neon/migrations/135_create_bronze_archive_org.sql`. Apply it
to the local warehouse with `psql $OPEN_NAVIGATOR_DATABASE_URL -f` that file. The seed has 763 uploaders: the 2026-12-19
survey matches plus 48 TV stations and city accounts of civic-question items whose titles and descriptions plainly name
one town and state. A station is left out when its titles name more than one town. "OpenPublica" is not in it: we load
Open Publica separately, and the reader never fetches it.

## Order

1. Priority 1: a civic question (data centers, short-term rentals, bike lanes, license plate readers, immigration
   enforcement, no-bid contracts). About 590 items from towns' own uploads in 2025-26.
2. Priority 2: a topic from `curated_topics.csv` (about 12,600 items).
3. Priority 3: everything else. Half of the items have no description, so these are screened later on their
   transcripts.

Inside a priority, items in places we lack come first (an uploader with no match, or a place with no 2025-26 meetings
of ours), then the newest. Ranking is a token n-gram lookup of the title, description and subjects against the topic
keywords and the question aliases, whole words only.

## Rules for every request

One request at a time, a User-Agent that names `open-navigator`, about 1 second apart, one retry on a dropped
connection, and the run **stops on any 403 or 429**. No login, no proxies, no YouTube. A run can be repeated: items
already read are skipped.

## How to run it

```bash
python -m ingestion.archive_org.community_media list --jsonl data/cache/coverage_gaps/2026-12-19/archive_org_community_media_meetings.jsonl
python -m ingestion.archive_org.community_media list --jsonl data/cache/coverage_gaps/2026-12-19/archive_org_2025_26_descriptions.jsonl   # adds descriptions
python -m ingestion.archive_org.community_media list --since 2026-12-19     # new items from the scrape API
python -m ingestion.archive_org.community_media rank
python -m ingestion.archive_org.community_media fetch-captions --max-priority 1 --limit 20 --dry-run
python -m ingestion.archive_org.community_media fetch-captions --max-priority 1 --limit 590
```

`fetch-captions` logs the items per hour. Budget about 2 requests per item at about 2.5 seconds: the priority-1 slice
is about an hour, the topic slice about 17 hours. Measure the first hour before a long run, as `AGENTS.md` asks.
Pass `--places-csv archive_org_places_vs_ours.csv` to put places we lack first. Tests:
`pytest packages/ingestion/tests/test_archive_org_community_media.py`.

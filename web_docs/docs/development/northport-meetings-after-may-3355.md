---
title: Northport meetings after May 2026
sidebar_label: Northport after May
description: Why Northport, AL looked stuck at 2026-05-18 — bronze kept loading; topic links and one caption gap explain the gap the owner saw (#3355).
---

# Northport meetings after May 2026

Issue: [#3355](https://github.com/getcommunityone/open-navigator/issues/3355). Checked on the local warehouse
(`localhost:5433`, `open_navigator`) on 2026-12-21.

## What looked wrong

`topic_transcript_link` for `northport_0155200` stopped at **2026-05-18**, and two December 2026 Northport council
votes in the news were missing from our served topic and decision paths. The open question was whether discovery had
stopped (channel moved, feed stalled, or junk-channel gate).

## Cause

**New City of Northport, AL meeting videos did not stop arriving after May.** The same YouTube channel kept loading:

| Field | Value |
|---|---|
| Jurisdiction | `northport_0155200` (Northport, AL) |
| Channel | `UCJ-CNcKaCdmLsmUN1Hhk_6Q` (City of Northport, AL) |
| Videos on that place | 251 in `gold.meeting_video_jurisdiction` |
| Newest bronze meeting date | **2026-11-16** (`Council Meeting - 11/16/2026`, `7IClk7DzEaA`) |
| Last channel load into bronze | 2026-12-17 |

On the channel's **Streams** tab (read 2026-12-21), the newest public council upload was still 11/16/2026. No December
2026 City of Northport, AL council video was on that channel yet. Search hits titled “December 17, 2026 Regular Council
Meeting” belong to **Village of Northport** (`UCJL_czoIquJYPRUjpGoCGQw`), a different government.

### Captions

Of the **16** Northport videos with `event_date` after 2026-05-18:

- **15** have a transcript path and a row in `gold.event_documents`.
- **1** has no caption: `QXT_j37Rr_Q` (Council Meeting - 6/1/2026) — YouTube returned `TranscriptsDisabled`.

So Done-when “meetings since May are in bronze, with captions” holds for every post-May upload that YouTube still
captions.

### Why the site still looked stuck at May 18

`gold.topic_transcript_link` for Northport still tops out at **2026-05-18** (760 links).
`intermediate.int_transcript_keyword_topic` has **0** rows for those post-May Northport videos, so the morning
topic scan has not linked them yet. That is a topic-pipeline lag (see
[Nightly rebuild guard](nightly-rebuild-guard.md) “Topics are tagged each morning”, and [#4523](https://github.com/getcommunityone/open-navigator/issues/4523)), not a discovery stop.

## Other Alabama places

Bronze max meeting date by Alabama place (`meeting_video_jurisdiction` ⋈ `bronze_event_youtube`), 2026-12-21:

| Bucket | Places |
|---|---|
| Bronze max on or before 2026-05-18 | **85** |
| Bronze max after May 18 and before 2026-10-01 | **11** |
| Bronze max on or after 2026-10-01 | **111** |
| Alabama places with at least one video | **258** |

Places whose bronze really stopped in May 2026 (examples): `russell_01113` (2026-05-15), `silas_0170416` (2026-05-05),
`white_hall_0181912` (2026-03-30). Northport is **not** in that set.

Separately, **85** Alabama places still have bronze meetings after May 18 while `topic_transcript_link` for that place
is empty or stuck on or before May 18 (same topic-scan lag as Northport). Examples: `homewood_0135800`,
`marshall_01095`, `bessemer_0105980`.

## Regression

`dbt_project/tests/assert_northport_captioned_after_may_3355.sql` fails if Northport loses every captioned meeting after
2026-05-18 on channel `UCJ-CNcKaCdmLsmUN1Hhk_6Q`.

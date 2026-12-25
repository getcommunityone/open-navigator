---
sidebar_position: 32
title: Meeting audio source decision
description: Why meeting audio for diarization is downloaded from YouTube, where it is stored, and the limits every run keeps.
---

# Meeting audio source decision

Decided November 27, 2026, by the owner, in session. Logged in
[#1255](https://github.com/getcommunityone/open-navigator/issues/1255) and
[#1270](https://github.com/getcommunityone/open-navigator/issues/1270). Follow-up to prefer government
portals: [#1256](https://github.com/getcommunityone/open-navigator/issues/1256).

## What was decided

Speaker diarization ([#1251](https://github.com/getcommunityone/open-navigator/issues/1251)) and the
comment-level dataset ([#1232](https://github.com/getcommunityone/open-navigator/issues/1232)) need the
meeting audio, not only captions. The owner's words: **"YouTube too, my call."** He accepts the
terms-of-service risk of downloading public government meeting recordings from YouTube.

- **Scope:** the 2026 data-center meetings (the videos behind `public.data_center_meeting_mention` and
  `public.data_center_meeting_lean` with a 2026 `meeting_date`), minus the rows
  `public.meeting_video_kind` marks as not a public meeting. On November 27, 2026 that was 942 videos.
- **Where the audio goes:** the owner's personal **Google Drive**, in the existing
  `CommunityOne/youtube_audio` folder (owner, November 27, 2026: "I mean to use Google Drive, not
  OneDrive"; the first plan named OneDrive and was dropped the same day,
  [#1270](https://github.com/getcommunityone/open-navigator/issues/1270)). Other sources get sibling
  folders under `CommunityOne` (`suiteone_audio`, `granicus_audio`), set by `--source`. Uploads go
  through the Drive API with rclone (remote `gdrive`), never through the Drive-for-desktop mount
  (`I:\My Drive`), whose cache sits on the nearly full C: disk.
- **Don't download twice** (owner, November 27, 2026): every run first inventories what we hold
  (the Google Drive folder, the bronze tracking columns, `data/cache/youtube_audio`) keyed by `video_id`
  and skips it. A file held only locally is uploaded, not downloaded again.

## Widened to every government meeting (December 9, 2026)

The owner widened the exception on December 9, 2026, logged in
[#2970](https://github.com/getcommunityone/open-navigator/issues/2970). The owner's words: **"we need to log a high
priority task to download all video youtube and other in opus audio format not high quality and store in azure and do
proper diarization - that is key to unlocking value"**. The original text above is kept as the record of the first
decision.

- **Scope:** every government meeting recording, not only the 2026 data-center meetings. In the downloader that is
  `--scope all-meetings --year <year>`: every video in `bronze.bronze_event_youtube` on a channel tied to a
  jurisdiction and dated in the year, minus the rows `public.meeting_video_kind` marks as not a public meeting. The
  data-center scope stays as it was.
- **Where the audio goes:** Azure Blob Storage, not Google Drive. The account is `stopennavprodeus001` and the
  container is `meeting-audio`, under `<state>/<jurisdiction>/` (owner, 2026-12-14, #3570, #3633;
  `hosting.azure.blob_store`). Google Drive (`--storage gdrive`) is still there for the older runs.
- **Quality:** mono Opus at 16 to 24 kbps, which is low quality but enough for speech. Every scope defaults to
  24 kbps, measured at 10.9 MB an hour (#3898). About 300,000 hours of YouTube meetings come to roughly 3.3 TB. The
  data-center scope used 64 kbps (29.4 MB an hour) until #3898; `--opus-bitrate` still sets any rate for a run. Every
  re-encode is mono.
- **Everything under "Limits every run keeps" still applies.** That means one download at a time, slowly, backing off
  and then stopping on a 403, a 429 or a bot check, no rotating proxies, and public government meetings only. It also
  means the rule against downloading twice.
- **Still to come on #2970:**
  - government portals first, then YouTube, then the Open Publica video link
    ([#1256](https://github.com/getcommunityone/open-navigator/issues/1256));
  - the Open Publica scope;
  - diarization on the stored audio
    ([#1251](https://github.com/getcommunityone/open-navigator/issues/1251)), with each GPU run approved by the
    owner in session;
  - the cost written down before any paid step.

## The conflict with AGENTS.md

AGENTS.md, "Privacy and data ethics", says to honour a site's terms and to cite or link where the terms
forbid automated collection. YouTube's terms forbid downloading. The repo's downloader also uses a
cookies file and yt-dlp's EJS challenge solver so YouTube lists formats at all. This page records the
owner's exception for this scope, widened on December 9, 2026 to every government meeting recording (above). It
does not widen the rule anywhere else.

## Limits every run keeps

- **Polite and slow:** one download at a time, several seconds' sleep (default 8 s plus jitter) between
  videos.
- **Back off, then stop:** a 403, a 429 or a YouTube bot check doubles the pause; three in a row stop the
  run (exit code 3). Never retry harder.
- **No rotating proxies, no Webshare,** no identity spoofing beyond what yt-dlp needs to work (its
  default client headers, `youtube_cookies.txt`, the EJS solver). The cookies file is a signed-in
  YouTube session. Since 2026-12-13 a person may refresh it when it goes stale, under the rule in
  AGENTS.md ("YouTube sign-in cookies", [#3483](https://github.com/getcommunityone/open-navigator/issues/3483));
  this replaces the earlier limit of "the existing cookies file only, no new cookies".
  The cookies file is sent only when YouTube answers "sign in", once per video, and never after a 403 or 429
  ([#4149](https://github.com/getcommunityone/open-navigator/issues/4149)). Until 2026-12-16 it went out with
  every request, and YouTube refused every sound file with a 403.
  yt-dlp sends its default browser-style headers; the EJS solver is fetched from GitHub at run time. YouTube is reached only through the VPN guard
  ([#488](https://github.com/getcommunityone/open-navigator/issues/488)).
- **Audio only,** re-encoded to mono Opus at 24 kbps (10.9 MB an hour, measured) on every scope (#3898).
- **Public government meetings only.**

## Preferred source

When a government portal (SuiteOne, Granicus) hosts the same meeting, the portal is the better source:
its terms allow access. Preferring it is [#1256](https://github.com/getcommunityone/open-navigator/issues/1256).

### archive.org before YouTube (December 16, 2026)

Open Publica keeps a copy of most of its recordings on archive.org, usually with a small MP3 beside the video. The
downloader reads those from archive.org, including the copy of a video that is also on YouTube, so they cost YouTube no
request ([#4127](https://github.com/getcommunityone/open-navigator/issues/4127)). On that date
`public.meeting_openpublica` had 32,631 archive.org meetings from 2026, about 54,662 hours.

- `--fetch-from archive` downloads only what archive.org holds. `--fetch-from youtube` downloads only the rest.
- `--scope openpublica` covers every Open Publica meeting of the year.
- Requests go one at a time as `open-navigator`. A 403 or a second 429 counts as a block, as it does for YouTube.
- Recordings on any other host are counted and left out until #1256.

## How to run it

`packages/scrapers/src/scrapers/youtube/README_AUDIO_DOWNLOAD.md`, section "Meeting audio to Google Drive".

## Tracking table (#2970)

`bronze.bronze_meeting_audio` holds one row per `(source, source_id)`: blob URL, bytes, codec, bitrate, `fetched_at`,
`status` and `error`. `scrapers.youtube.download_meeting_audio` upserts a `stored` row after each verified upload
(migration `140_create_bronze_meeting_audio.sql`). Duration, `meeting_id` and the non-YouTube sources are still to come.

## Speaker turns table (#2970)

`bronze.bronze_meeting_diarization` (migration 141) holds one row per speaker turn, keyed `(source, source_id, turn_index)` to `bronze.bronze_meeting_audio`. `python -m llm.gpu.diarization_bronze` turns a `*.diarized.json` result into those rows (count only unless `--apply`). Labels are model labels such as `SPEAKER_00`, never names. No GPU run is started by this step; each run needs the owner's yes.

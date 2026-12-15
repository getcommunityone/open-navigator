---
sidebar_position: 70
title: Facebook meeting downloader
description: How a person saves a town's public meeting from Facebook, one video at a time, so the paid reader can turn it into residents' sides on the topic maps (#3465).
---

# Facebook meeting downloader

Many towns post their council and commission meetings only on Facebook, so those meetings never reached a
transcript and their residents' sides were missing from the topic maps. The owner decided on 13 December 2026
(#3465, `AGENTS.md` "Scraping") that a person may save such a public government meeting one video at a time, for
public-interest civic reporting. This page is the tool for that.

## The rule

- **One video, chosen by a person.** The tool takes a single public video link the person gives. It refuses a
  page, post, group, profile or playlist, and nothing loops it over a list.
- **Logged off and named.** No cookies and no login. The user agent names `open-navigator`.
- **Stop when refused.** A login wall, bot check, 403 or 429 stops it, and it does not retry.
- **Keep the source.** Each save is a row in `bronze.bronze_manual_recording` with the Facebook link and the time
  saved. Only the audio is kept.

## An official source (#3510)

Owner, 2026-12-13: "We need the facebook meetings to be official sources." A government's own Facebook page is an
official source of its meetings, like its YouTube channel.

- **The lookup prompt** (`pairs.RECORDING_RULE`) accepts a video on the government's own Facebook page as the
  meeting's recording, and still rules out news and residents', campaign or advocacy posts.
- **The matcher** counts a Facebook video link (`/videos/`, `/watch?v=`, `/reel/`, `/share/v/`, `fb.watch`) as a
  recording link (`matcher.is_facebook_video`, the downloader's own check); a page or post link isn't one. A link to
  a video we have saved matches that recording (`video_link`, `video_id = facebook:<id>`, from
  `matcher.facebook_video_key` and `store.fetch_by_video`), and counts as read once it has been read.
- **The admin page** fills step 3 with Google's link when it is already a Facebook video. The person opens it, checks
  it's on the government's own page, and clicks Download.

Saving still goes one video at a time, by a person (the rule below).

## The admin page

The easiest way is the admin page **Facebook meetings** (`/admin/facebook-meetings?state=AL`, #3473), next to Website
lookup. It shows one meeting at a time, newest first, and walks the steps:

1. The meeting: place, body, date, topic, and the page Google named for it.
2. **Search Facebook videos** opens a Facebook video search in a new tab. Find the government's own upload and copy
   the link of the video itself (it has `/videos/` or `/watch` in it).
3. Paste the link and click **Download**. A page, post or profile link is refused at once. The save runs in the
   background (a full meeting takes a few minutes), and the page shows the saved file's length or why it stopped
   (a login wall, bot check, 403 or 429). Only one download runs at a time. Skip moves to the next meeting.

The page's API is `GET /api/admin/facebook-meetings?state_code=AL`, `POST /api/admin/facebook-meetings/download` and
`GET /api/admin/facebook-meetings/download/{job_id}`, all admin-only. A download's status is kept in the API's memory,
so a restart forgets it; the saved row in `bronze.bronze_manual_recording` stays.

The page lives in this repo, not agile-navigator, by the owner's decision (2026-12-13): it works on the warehouse's
meeting lookup tables and saves into this machine's `data/cache`, which agile-navigator can't reach.

## Steps without the page

1. List the meetings we hold no recording of, from the [meeting lookup](./meeting-lookup-paste.md):

   ```bash
   python -m ingestion.manual_recording.facebook list --state AL
   ```

   Or, in a Claude chat with the meeting-lookup admin MCP server, ask for `facebook_meetings`.

2. Find each meeting's video on the government's Facebook page, and save it:

   ```bash
   python -m ingestion.manual_recording.facebook download \
     --url "https://www.facebook.com/<page>/videos/<id>" \
     --jurisdiction-id <jurisdiction_id> --date 2026-05-12 [--meeting-lookup-id <id>]
   ```

   In a chat, give the link to `facebook_download`. The audio lands in `data/cache/manual_recordings/facebook/<state>/`.

3. Write the paid reader's entries, then read them (a paid run waits for the owner's yes and a cap):

   ```bash
   python -m ingestion.manual_recording.facebook entries --state AL --out al-facebook.json
   python -m llm.gemini.audio_extract batch --meetings al-facebook.json --out <progress.json> --cap-usd <cap> --allow-gemini
   ```

   Each entry is `{"video_id": "facebook:<id>", "media_url": "<saved file>", "place", "state", "date", "minutes"}`.
   `llm.gemini.openpublica_audio.download_audio` reads a saved file directly, with no fetch.

4. Load the results as usual (`python -m llm.claude.load_pass2`) and rebuild the named meeting-reading models.

## Where it shows

`stg_manual_recording` types the bronze table. `meeting_reading` places a `facebook:` reading at the government the
person named, and its `video_url` is the Facebook link, so every side on the map links back to the meeting it came
from.

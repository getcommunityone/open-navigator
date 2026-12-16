---
title: Browser Gemini drip reads the warehouse transcript
description: The browser Gemini runner sends each meeting's warehouse captions in the prompt and skips videos without them, instead of asking Gemini to watch the YouTube link.
---

# Browser Gemini drip reads the warehouse transcript

Issue [#626](https://github.com/getcommunityone/open-navigator/issues/626), under the recent-meeting drip story
[#624](https://github.com/getcommunityone/open-navigator/issues/624). Code:
`packages/llm/src/llm/gemini/browser_policy_analysis.py` (`python -m llm.gemini.browser_policy_analysis`).
Companion page: [Browser Gemini sends each prompt once](./browser-gemini-send-once.md) (#625).

## The problem it fixes

The browser runner told Gemini to watch the meeting's YouTube URL. Gemini often answered
`{"_error": "Unable to access or transcribe the YouTube video"}`, and the run was wasted. The warehouse already holds
YouTube captions for many meetings in `bronze.bronze_event_youtube_transcript`.

## What the runner sends now

- **Part 1 carries the transcript.** For each video the runner reads the warehouse row with
  `llm.gemini.transcript_db.fetch_db_transcript` and puts it in the prompt's `<transcript>` slot. Timed segments become
  `[HH:MM:SS] text` lines; an untimed row falls back to its raw text. The block names its source (table, timed or not,
  auto-generated or not) and says the captions have no speaker labels.
- **Long transcripts are cut for the browser.** Pasting more than about 40,000 characters into gemini.google.com is
  unreliable, so the text is cut at a line break before `BROWSER_TRANSCRIPT_MAX_CHARS` (40,000) and the block says
  the rest of the meeting is not shown, so the model doesn't report items from it.
- **The YouTube URL is metadata.** MEDIA CONTEXT still lists the URL for `meeting.media_sources[]`, but says the
  transcript is the analysis source, not to watch the video, and to set `meeting.input_modality` to `transcript_text`.
- **No transcript, no send.** A video with no usable warehouse row is skipped with a log line. Fetching missing
  captions (`youtube_transcript_api`, yt-dlp) and Whisper or other speech-to-text stay separate steps.
- The single-prompt mode (`--prompt-file`) gets the same transcript and the same skip.

## For operators

- `--newest N` picks the N newest videos (by published date) that the warehouse marks `has_transcript`, for the
  subscription drip.
- `--only-has-transcript` applies the same filter with the usual `--limit` and ordering.
- `--dry-run` shows the Part 1 prompt with a placeholder where each video's transcript will go.

Still to check on the owner's machine: a Tuscaloosa drip over CDP that gets past Part 1 for a video with captions
(the issue's last Done-when line). It needs the signed-in browser and the warehouse, so a cloud session can't run it.

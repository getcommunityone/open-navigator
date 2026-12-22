---
title: One-minute demo script
sidebar_label: One-minute demo script
description: A 60-second script showing one real question, its answer, and the public meeting record behind it on CommunityOne Navigator (#4298).
---

# One-minute demo script (#4298)

For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

A short screen recording (~60 seconds) showing one real civic question, the answer on **CommunityOne Navigator**, and the exact public meeting record behind it. Designed to read cleanly **without sound**, using captions.

## Status

- Script drafted from live `dev` warehouse records on **2026-12-19**.
- **Not yet recorded or approved.** Record on the live site after the release carrying the new CommunityOne Navigator logo, check the audio/video by hand (see checklist below), and get the owner's approval before posting anywhere.
- Who suggested the demo, and the thank-you draft sent once it is out, stay in the private tracker (`agile-navigator`), not in this repository.

## Chosen example (officials and public record only)

No private resident is named, quoted, or shown in this example.

| Field | Value (from `dev` database, 2026-12-19) |
|---|---|
| **Question** | Did Phenix City Council approve an agreement with Alabama Power for LED street lights? |
| **Place and body** | Phenix City, AL · Phenix City Council (`phenix_city_0159472`) |
| **Meeting date in catalog** | `2026-05-20` (clerk reads `"this 19th day of May 2026"` in the resolution text at `20:54` — confirm date on the video before recording) |
| **Decision record** | `event_decision_id = bcc5edc494230a3a7c520e5d5561d494` |
| **Headline** | `Agreement authorized for LED street light conversion` |
| **Outcome & vote tally** | `Approved` · **5 yes, 0 no** (matches both `public.event_decision` and `public.meeting_reading_vote`) |
| **Decision page** | `https://www.communityone.com/decisions/bcc5edc494230a3a7c520e5d5561d494` |
| **Meeting page (resolution reading)** | `https://www.communityone.com/meetings/4231?t=1254` |
| **Meeting page (roll-call vote)** | `https://www.communityone.com/meetings/4231?t=1302` |
| **Source recording (resolution reading, 20:54)** | `https://www.youtube.com/watch?v=ouXn_O5-GS8&t=1254s` |
| **Source recording (roll-call vote, 21:42)** | `https://www.youtube.com/watch?v=ouXn_O5-GS8&t=1302s` |

### Verbatim record excerpts (`public.event_documents` and `public.meeting_reading_turn`, `video_id = ouXn_O5-GS8`)

- **Auto-generated caption segments (`1252.48s`–`1280.88s`):**
  > `"it resolved by the city council of the city of Penn City, Alabama, authorize the mayor, city manager to sign and enter into agreement with Alabama Power to install the following street lights and pay the monthly electric service to Alabama Power Company for the street light as follows. One, install 153 W LED street light 5,0001 to 8500 lumens type 2 grade 4000K on nose row. pass approved and adopted this 19th day of May 2026."`
  *(Note: auto-generated captions misspell `"Phenix City"`, `"5,001"`, `"gray"`, and `"those roads"`. Check the audio by hand before publishing any cleaned quote.)*
- **Roll-call vote turns (`1290s`–`1308s`, official/staff turns):**
  - `"Motion to approve."` (`1290s`)
  - `"Any comments or discussion?"` (`1298s`)
  - Five `"Yes."` votes (`1303s`, `1304s`, `1305s`, `1307s`, `1308s`) matching the recorded `5–0` tally.
- **Decision statement (`public.event_decision`):**
  > `"The council authorized the mayor and city manager to enter into an agreement with Alabama Power to replace existing roadway street lights with LED fixtures and pay monthly electric service."`

## 60-second shot list and captions

Record at 1280×720 or 1920×1080 on desktop, plain cursor, no browser bookmarks bar or personal tabs. Burn in captions so the video reads without sound.

| Time | On screen | On-screen caption (no sound needed) |
|---|---|---|
| `0:00–0:06` | `communityone.com` home with the new **CommunityOne Navigator** logo | **CommunityOne Navigator:** every answer links to the public record. |
| `0:06–0:16` | Type in `/search`: `Phenix City LED street light` and open the matching decision result | **Question:** Did Phenix City Council approve an agreement with Alabama Power for LED street lights? |
| `0:16–0:30` | Decision page `/decisions/bcc5edc494230a3a7c520e5d5561d494` showing the headline, decision statement, and `Approved` (`5 yes, 0 no`) | **Answer:** Approved, 5–0. Agreement with Alabama Power to replace roadway street lights with LED fixtures. |
| `0:30–0:44` | Click through to `/meetings/4231?t=1254`; highlight the transcript passage for the resolution reading | **The record:** the meeting transcript at 20:54, word for word from the public meeting. |
| `0:44–0:54` | Jump to `/meetings/4231?t=1302` (or play the embedded video at `21:42` through `21:50`) showing the 5–0 roll-call vote | **Check it yourself:** jump straight to the roll-call vote at 21:42 in the council's own recording. |
| `0:54–1:00` | End card: **CommunityOne Navigator** logo, `communityone.com`, and the neutrality line | **For information and research only.** CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion. |

## Accompanying still image and two-sentence post text

- **Still image:** One frame from `0:38` showing the split view of the decision summary (`Approved`, `5 yes, 0 no`) next to the transcript passage and timestamped video link on `/meetings/4231?t=1254`. No private resident visible.
- **Two sentences for posts and emails:**
  > CommunityOne Navigator connects local government decisions straight to the public record behind them. In this one-minute example, a question about Phenix City Council's vote on LED street lights opens the 5–0 vote summary, the transcript at 20:54, and the council's own recording at the roll-call vote.

## Pre-publish checklist (human verification required)

- [ ] **Listen to `ouXn_O5-GS8` from `20:50` to `21:52`:** confirm the exact wording of `"153 W LED street light"` vs `public.meeting_reading_vote`'s `"153 LED street lights"` vs `smart_brevity.by_the_numbers`'s `"six 207-watt lights and 33 existing 207-watt lights"`. Fix any mismatch on the decision record or choose another clip before recording.
- [ ] **Confirm the meeting date:** `event_meeting.meeting_date` is `2026-05-20`, while the resolution text says `"19th day of May 2026"`. Show whichever date the official video title/minutes confirm.
- [ ] **Confirm privacy:** verify no private resident is named, quoted, or visible in any frame between `0:00` and `1:00` (including suggested/related cards on screen).
- [ ] **Confirm brand name and logo:** video uses **"CommunityOne Navigator"** everywhere and is recorded after the live release carrying the new logo.
- [ ] **Owner approval:** owner watches the silent (captioned) cut and approves before posting anywhere.
- [ ] **Private follow-up:** after publishing, owner sends the thank-you link to the publisher tracked in `agile-navigator`.

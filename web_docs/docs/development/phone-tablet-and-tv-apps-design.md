---
title: Phone, tablet and TV apps
description: The proposed design for the iPhone, Android and Roku apps, and what must be true before building starts.
---

# Phone, tablet and TV apps

Issue [#6097](https://github.com/getcommunityone/open-navigator/issues/6097). The owner asked for this design on
1 January 2027. **Status: proposed.** Nothing here is built, and each app gets its own issue before work starts.

## What each app holds

| App | Holds | Leaves out |
|---|---|---|
| iPhone and Android phone | Home, Reels, My Town, Maps, search, alerts | Admin pages |
| iPad and Android tablet | The same, with two panes side by side | Admin pages |
| Roku TV | Reels, full meetings, and a chosen town's clips | Maps, search by typing, sign-in |

The menu, colours and type come from the [brand kit](./brand-kit.md). The brand kit calls the third tab "Your Town";
the web app's code says "My Town". The designs follow the code.

## Phone

- **Menu:** four tabs at the bottom. iPhone marks the current tab with the line the website uses; Android uses a filled
  pill, which is its own convention.
- **Home:** the question, a search box, "Use my location", then Reels, What people are talking about, and Maps. It names
  no town until the reader picks one.
- **Reels:** the video, who is speaking, the outcome and the words on screen. When a decision has clips on both sides, two
  buttons of equal size switch between them.
- **My Town:** the town picker first, then the town's latest decision and its sections.
- **Alerts:** every switch starts off. The phone asks for permission only after the reader turns one on. What may be sent
  follows [Weekly email and alerts](./weekly-email-and-alerts-design.md). Following needs sign-in; browsing doesn't.

## Tablet

The menu moves to the left side and the spare width shows the next thing the reader would have tapped:

- Reels: the clip, with the rest of the meeting beside it.
- My Town: the sections, with the decision beside them.
- Maps: the map, with the record beside it.

The designs are drawn sideways (1180 × 820). Held upright, the tablet drops to one pane, as the website does.

## Roku TV

Two screens: choose a clip, and watch it. Everything works with the remote's arrows and OK button, the chosen item has a
thick outline, and captions are always on.

**It can only play clips that are a plain video file.** `GET /api/reels` marks each clip's `player` as `youtube`, `file`
or `vimeo`. Roku has no web page player, so the app would list only `player = 'file'` clips that have a `media_url`.
How many there are is not known yet: count them in the warehouse before building. If there are too few to fill a screen,
the Roku app waits. We don't download YouTube videos to get around this (see [Reels](./reels-design.md)).

## How to build them

- **iPhone and Android:** one app around the existing web app, with the screens packed inside it (Capacitor is the
  candidate). It reuses the React code, and one fix reaches both phones.
- **Apple can refuse an app that is only a website in a frame** (App Review Guideline 4.2). Alerts, sharing, location and
  an offline screen are there for the reader, and they are also what makes it an app.
- **Roku:** a separate small app in Roku's own language, BrightScript. It shares the API and no screen code.

## Before building starts

1. Production serves the new Reels. On 1 January 2027 `https://www.communityone.com/api/reels` returned 404.
2. The owner agrees the design.
3. The Apple and Google developer accounts exist in the nonprofit's name. Check the current fees, and Apple's nonprofit
   fee waiver, when applying.
4. For Roku only: the count of playable clips.

## Rules that apply in every app

- The neutral line from `web_app/src/utils/neutralLine.ts` shows on screens about decisions, on the TV too.
- Residents are shown as the record shows them, shortened to "First L.", or as "Resident".
- A looked-up location is used once and not stored.
- No give links for organizations the [neutrality rules](./nonprofit-law-and-neutrality.md) exclude.
- A missing figure or clip shows an empty state, never a stand-in.

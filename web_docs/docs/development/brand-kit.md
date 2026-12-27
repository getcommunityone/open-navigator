---
title: Brand kit
description: The logo, icons, fonts, colors, news, meeting and event cards, effects and topic pictures, on one page to hand to a person or an AI model.
---

# CommunityOne Navigator: brand reference

Values copied from the web app's code. Use them exactly. Do not invent other colors, fonts or logos.

To hand this to an AI model, give it this address: `https://raw.githubusercontent.com/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit.md`. Copied from the code on December 26, 2026; if the two differ, the code is right.

## The logo (use exactly this)

![CommunityOne Navigator logo](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit-images/logo.png)

The logo is the whole lockup, left to right:

1. A ring: 34px circle, 2px solid #0d9488, white inside, with "C1" in #0f766e, IBM Plex Mono, weight 800, 13px.
2. A 10px gap.
3. Two lines of text: "CommunityOne" (Playfair Display 700, 18px, #1c1917, letter-spacing -0.02em) over "Navigator"
   (Source Sans 3 600, 12px, #57534e, letter-spacing 0.02em).

```html
<div style="display:flex;align-items:center;gap:10px;color:#1c1917">
  <div aria-hidden="true" style="width:34px;height:34px;border-radius:50%;border:2px solid #0d9488;display:grid;place-items:center;font-family:'IBM Plex Mono',monospace;font-weight:800;font-size:13px;color:#0f766e">C1</div>
  <div>
    <div style="font-family:'Playfair Display',Georgia,serif;font-size:18px;font-weight:700;line-height:1.05;letter-spacing:-0.02em">CommunityOne</div>
    <div style="font-family:'Source Sans 3',system-ui,sans-serif;font-size:12px;font-weight:600;letter-spacing:0.02em;color:#57534e">Navigator</div>
  </div>
</div>
```

Rules:
- Show the ring and both lines together. On a phone's top bar the ring may stand alone.
- Never redraw it, recolor it, add a gradient or use a picture of a bridge.
- Never write "Open Navigator".
- The picture is a small screenshot for reference. Build the logo from the code, not by enlarging the picture.

## Browser tab and phone icons (the ring alone)
Files: `favicon.ico` (16, 32, 48, 64), `communityone_logo.svg`, `communityone_logo_64.png`, and on a white square for
phones `communityone_logo_192.png` and `communityone_icon_512.png`.

- [favicon.ico](https://raw.githubusercontent.com/getcommunityone/open-navigator/main/web_app/public/favicon.ico)
- [communityone_logo.svg](https://raw.githubusercontent.com/getcommunityone/open-navigator/main/web_app/public/communityone_logo.svg)
- [communityone_logo_64.png](https://raw.githubusercontent.com/getcommunityone/open-navigator/main/web_app/public/communityone_logo_64.png)
- [communityone_logo_192.png](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/communityone_logo_192.png)
- [communityone_icon_512.png](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/communityone_icon_512.png)

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 34 34" width="200" height="200">
  <circle cx="17" cy="17" r="16" fill="#fff" stroke="#0d9488" stroke-width="2"/>
  <g fill="#0f766e"><path transform="translate(9.200 21.537) scale(0.013000 -0.013000)" d="M316 -12Q176 -12 108.5 82.5Q41 177 41 349Q41 521 108.5 615.5Q176 710 316 710Q370 710 411.5 695.5Q453 681 483.0 655.0Q513 629 532.5 592.0Q552 555 563 509L423 475Q417 500 409.0 521.0Q401 542 388.5 557.0Q376 572 357.5 580.5Q339 589 313 589Q252 589 226.5 541.5Q201 494 201 410V288Q201 204 226.5 156.5Q252 109 313 109Q365 109 388.5 141.0Q412 173 423 223L563 189Q552 143 532.5 106.0Q513 69 483.0 42.5Q453 16 411.5 2.0Q370 -12 316 -12Z"/><path transform="translate(17.000 21.537) scale(0.013000 -0.013000)" d="M94 0V121H282V589H273L131 403L35 478L202 698H432V121H580V0Z"/></g>
</svg>
```

```html
<link rel="icon" type="image/svg+xml" href="/communityone_logo.svg">
<link rel="icon" type="image/png" sizes="64x64" href="/communityone_logo_64.png">
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="apple-touch-icon" href="/communityone_logo_192.png">
```

## Mission and impact (use these words exactly)

**CommunityOne: One Map for Every Community**

### Our Mission

Every person deserves to find the help they need and have a voice in the decisions that shape their lives. But public
resources are scattered, gaps go unseen, and communities are left navigating alone.

CommunityOne changes that. One platform connects residents, leaders, and funders to what's really happening on the
ground — so every community can be seen.

### Our Impact

One platform connecting residents, leaders, and funders to what's really happening on the ground.

On the site: "Our Impact" (centred, Playfair Display 800), its sentence, then a teal pill button "View Our Strategic
Plan". Under it a white card (1px #e7e5e4, radius 18px, 720px wide) holds "Our Mission", the line "CommunityOne: One Map
for Every Community", the two paragraphs and a dark "Start Exploring →" button.

## Footer (every page)

The footer always includes:

- Chat & Contact
- Impact
- Privacy Policy
- Terms of Service
- Data Provider Terms
- CommunityOne Navigator · a 501(c)(3) nonprofit · EIN 42-2467803 · Tuscaloosa, Alabama

White, with a 1px #e7e5e4 line above it. Links are 13px, weight 600, #57534e, underlined. The last line is 12.5px
#78716c, and "EIN 42-2467803" links to https://projects.propublica.org/nonprofits/organizations/422467803.

## Neutrality line

On pages about legislation, ballot measures, candidates, places of worship or giving, show where a reader will see it:

> For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

## Fonts (Google Fonts)

```html
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;600;700;800;900&family=Source+Sans+3:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&family=Merriweather:wght@700;800&family=Inter:wght@700&display=swap">
```

| Use | Font stack |
|---|---|
| Headings (h1, h2) | 'Playfair Display', Georgia, serif; letter-spacing -0.01em |
| Body, buttons, menus, small headings | 'Source Sans 3', system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; line-height 1.5 |
| Card titles and the event day number | Merriweather 700, Georgia, serif |
| Card tags and the meeting line | Inter 700, 'Source Sans 3', sans-serif |
| Labels and the C1 mark | 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace |

## Colors

```css
:root {
  --teal: #0d9488;          /* header ring, active-link underline, avatar ring */
  --teal-dark: #0f766e;     /* primary buttons, links, active text (AA on white) */
  --teal-darker: #115e59;   /* hover */
  --teal-100: #ccfbf1;
  --teal-50: #f0fdfa;
  --teal-tint: rgba(13,148,136,0.08);
  --teal-border: rgba(13,148,136,0.35);
  --ink: #1c1917;           /* header text, dark buttons */
  --ink-hover: #292524;
  --text: #0f172a;          /* body text */
  --nav-text: #3f3f3a;
  --text-secondary: #44403c;
  --text-muted: #57534e;
  --line: #e7e5e4;          /* borders, header rule */
  --line-light: #f5f5f4;
  --page: #fafaf9;          /* page background */
  --surface: #ffffff;       /* header and cards */
  --alert: #b91c1c;         /* notification count only */
}
```

## Shapes
- Header: white, 1px solid #e7e5e4 under it, content width 1280px, padding 5px 20px.
- Nav links: 15px, weight 600; the current one is #0f766e with a 3px #0d9488 underline.
- Buttons: radius 10px, 14px, weight 700, at least 40px tall. Primary #0f766e with white text; sign-in #1c1917.

## News and meeting cards

![A news card and a public meeting card](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit-images/example-news-meeting.png)

A picture fills a 16:9 frame; the words sit over it on a dark shade, starting top left. Radius 6px.

Content, top to bottom:

| Part | News | Public meeting |
|---|---|---|
| Tag (icon and word) | "News" on amber #fbbf24, dark words | "Public meeting" on teal #0f766e, white words |
| Subject beside the tag | "Local news" or the topic | The topic |
| Title (2 lines at most) | The article's headline | What was decided |
| Under the title | none | Meeting body and day: "Council Administration and Policy Committee · Tue, Dec 15" |
| Bottom | Publisher • By author • age | Outcome chip, vote, decision squares |
| Bottom right, always | Picture credit | Picture credit |

Outcome chips: approved #bbf7d0 on #14532d; on hold #fde68a on #451a03; denied #fecaca on #7f1d1d; other #e7e5e4 on
#1c1917. The colour goes on the chip, never on the title.

```html
<article class="story-card story-card--linked" style="--i:0">
  <img class="story-card__picture" src="https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/city-hall-400.webp" alt="">
  <div class="story-card__scrim" aria-hidden="true"></div>
  <div class="story-card__text">
    <p class="story-card__kicker">
      <span class="story-card__tag story-card__tag--meeting">Public meeting</span>
      <span class="story-card__subject">Governance and administration</span>
    </p>
    <h3 class="story-card__title"><a href="/meetings/ID">Headline from the record</a></h3>
    <p class="story-card__subtitle">Meeting body · Tue, Dec 15</p>
    <div class="story-card__meta">
      <p class="story-card__outcome"><span class="story-card__chip story-card__chip--approved">Approved</span></p>
    </div>
  </div>
  <p class="story-card__credit"><a href="#">AI illustration</a>, <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0</a>, via Google Gemini</p>
</article>
```

For news, use `story-card__tag--news`, the word "News", no subtitle, and `<p class="story-card__meta">Publisher • By Name • 9 days ago</p>`.
Icons are Heroicons outline: `newspaper` for news, `building-library` for meetings, 14px.

### Effects

| When | What happens |
|---|---|
| On load | Each card rises 6px into place over 0.6s, cubic-bezier(0.16, 1, 0.3, 1). Cards start 110ms apart (`--i` is 0, 1, 2…). Opacity stays 1, so words never hide. |
| Picture loading | The card is dark (#0a141e) until the picture arrives; pictures load lazily, and the fixed 16:9 frame stops the page jumping. |
| Mouse over | The picture grows to 1.03 and the dark shade fades to 45%, over 0.6s ease. Both go back when the pointer leaves. Only cards with a link move. |
| Keyboard focus | A 3px #0f766e outline round the whole card. |
| Reduced motion | No rise, no zoom, no fade. |

The whole card is clickable and opens our own page for the record, in the same tab.

### Card styles (copy as they are)

```css
/* A story card: the picture fills a 16:9 frame and the words sit over it, bottom left (#4369). Same type and green dash as
   the town banner (PlacePhotoHeader.css). */
.story-card {
  position: relative;
  container-type: inline-size; /* the words and the shade follow the card's own width, not the window's */
  display: flex;
  align-items: stretch;
  aspect-ratio: 16 / 9;
  min-height: min-content; /* a long meeting name makes the card taller, never cut off */
  overflow: hidden;
  border-radius: 6px;
  background: #0a141e;
  animation: story-card-in 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
  animation-delay: calc(var(--i, 0) * 110ms);
}
.story-card__picture {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.6s ease;
}
/* Pointing at a card brings the picture a little closer and eases the shade off; both go back when the pointer leaves. The
   words keep their own shade. The town banner does the same (PlacePhotoHeader.css, #4384). A card with no page of ours
   has no link, so it doesn't move (#4890). */
.story-card--linked:hover .story-card__picture { transform: scale(1.03); }
.story-card--linked:hover .story-card__scrim { opacity: 0.45; }
.story-card__scrim {
  position: absolute;
  inset: 0;
  pointer-events: none;
  transition: opacity 0.6s ease;
  background: linear-gradient(25deg, rgba(10, 20, 30, 0.5) 0%, rgba(10, 20, 30, 0.22) 42%, rgba(10, 20, 30, 0.05) 68%, rgba(10, 20, 30, 0) 100%);
}
/* The words carry a strong dark shade across the full card height so white text stays readable over busy video frames and
   slides (#4384, #5347). */
.story-card__text {
  z-index: 1; /* a flex item, not positioned: the link's ::after must fill the card, not this box. The z-index keeps that
                 ::after in this layer, so the picture's credit (z-index 2) sits above it and its links work. */
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 100%;
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  padding: 1.05rem 1.1rem 1.95rem; /* top-aligned so green bars and headlines line up across cards; room below for credit */
  background: linear-gradient(to bottom, rgba(10, 20, 30, 0.84) 0%, rgba(10, 20, 30, 0.78) 55%, rgba(10, 20, 30, 0.82) 100%);
  color: #fff;
  text-shadow: 0 1px 10px rgba(0, 0, 0, 0.55);
}
.story-card__kicker {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 9px;
  margin: 0 0 6px;
  font-family: Inter, 'Source Sans 3', sans-serif;
  font-size: 0.7rem;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
/* What the card is: a public meeting (teal) or news (amber), in words, an icon and a colour (#5093). */
.story-card__tag {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 4px;
  letter-spacing: 0.04em;
  text-shadow: none;
}
.story-card__tag--meeting { background: #0f766e; color: #fff; }
.story-card__tag--news { background: #fbbf24; color: #1c1917; }
.story-card__subject { min-width: 0; overflow-wrap: break-word; }
.story-card__title {
  display: -webkit-box;
  flex: none;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  max-width: 40rem;
  margin: 0;
  font-family: Merriweather, Georgia, serif;
  font-size: 1.15rem;
  font-style: normal;
  font-weight: 700;
  line-height: 1.28;
  color: #fff;
}
.story-card__subtitle {
  flex: none;
  margin: 0.25rem 0 0; /* the meeting's name wraps; it is never cut off (#5093) */
  font-family: Inter, 'Source Sans 3', sans-serif;
  font-size: 0.82rem;
  font-weight: 600;
  line-height: 1.25;
  color: rgba(255, 255, 255, 0.92);
}
/* The whole card opens the story; the link itself is the headline. */
.story-card__title a::after { content: ''; position: absolute; inset: 0; }
.story-card__title a:focus { outline: none; }
.story-card:focus-within:has(a:focus-visible) { outline: 3px solid #0f766e; outline-offset: 2px; }
.story-card__meta {
  margin: auto 0 0;
  padding-top: 6px;
  font-size: 0.78rem;
  line-height: 1.3;
  color: rgba(255, 255, 255, 0.94);
}
/* The outcome's colour is on its chip, never on the title (#5093). Dark words on light chips: at least 6.9 to 1. */
.story-card__outcome,
.story-card__counts { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin: 0; }
.story-card__counts { margin-top: 4px; }
.story-card__chip { padding: 1px 8px; border-radius: 999px; font-weight: 700; text-shadow: none; color: #1c1917; background: #e7e5e4; }
.story-card__chip--approved { background: #bbf7d0; color: #14532d; }
.story-card__chip--held { background: #fde68a; color: #451a03; }
.story-card__chip--denied { background: #fecaca; color: #7f1d1d; }
.story-card__pips { display: inline-flex; flex-wrap: wrap; gap: 3px; }
.story-card__pip { width: 9px; height: 9px; border-radius: 1px; background: #a8a29e; }
.story-card__pip--approved { background: #22c55e; }
.story-card__pip--held { background: #f59e0b; }
.story-card__pip--denied { background: #ef4444; }
/* The picture's credit, bottom right, like a town photo's (PlacePhotoHeader.css, #4788). It sits in the space below the
   words, so it never covers them, and above the card's link, so its own links can be clicked. */
.story-card__credit {
  position: absolute;
  right: 0.7rem;
  bottom: 0.35rem;
  z-index: 2;
  margin: 0;
  max-width: calc(100% - 1.4rem);
  font-size: 0.66rem;
  line-height: 1.25;
  text-align: right;
  padding: 2px; /* room for a link's focus ring */
  white-space: nowrap; /* about 180px wide: one line on the narrowest card (315px) */
  color: rgba(255, 255, 255, 0.8);
  text-shadow: 0 1px 6px rgba(0, 0, 0, 0.6);
}
.story-card__credit a { color: inherit; text-decoration: underline; text-underline-offset: 2px; }
.story-card__credit a:hover { color: #fff; }
.story-card__credit a:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }

@container (min-width: 440px) {
  .story-card__text { padding: 1.35rem 1.6rem 1.7rem; }
  .story-card__credit { right: 1rem; bottom: 0.45rem; font-size: 0.7rem; }
  .story-card__title { font-size: 1.35rem; }
}
@container (min-width: 600px) {
  .story-card__text { padding: 1.6rem 2.2rem 2rem; }
  .story-card__credit { right: 1.2rem; bottom: 0.55rem; font-size: 0.72rem; }
  .story-card__title { font-size: 1.75rem; line-height: 1.2; }
  .story-card__meta { font-size: 0.95rem; }
}

@keyframes story-card-in { from { opacity: 1; transform: translateY(6px); } to { opacity: 1; transform: none; } }

@media (prefers-reduced-motion: reduce) {
  .story-card { animation: none; }
  .story-card__picture,
  .story-card__scrim { transition: none; }
  .story-card:hover .story-card__picture { transform: none; }
}
```

## Events

![The events list](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit-images/example-events.png)

A list of rows, not picture cards.

- **Filter pills:** "All events" first, then one per kind present. The chosen pill is #0f766e with white words. A count,
  "Showing 11 events", sits at the right. A 2px #111827 rule runs under them.
- **Date block** (58px wide): month, two-digit day (Merriweather 1.45rem), weekday. Its 3px top edge takes the kind's colour.
- **Middle:** a kind badge (icon and word), time or "Through Sun, Jan 3", the title, then place and host.
- **Right:** "Tickets ↗" (teal, only when there is a link) over "+ Calendar" (white with a border).
- **Under the list:** where the listings came from, when they were read, and "A listing is not an endorsement."

| Kind | Text colour | Background | Icon (lucide) |
|---|---|---|---|
| Concert | #0f766e | #e6f4f1 | music |
| Civic | #1e3a5f | #e8edf4 | landmark |
| Community | #6b3478 | #f3ebf5 | users |
| Festival | #55601c | #eff1e1 | sparkles |
| Sports | #8a4f00 | #fbf0db | trophy |
| Other event | #374151 | #eef1f0 | ticket |

```html
<li class="event-row" data-category="event">
  <time class="event-row__date" datetime="2026-11-23">
    <span class="event-row__month">Nov</span><span class="event-row__day">23</span><span class="event-row__weekday">Mon</span>
  </time>
  <div class="event-row__body">
    <p class="event-row__meta"><span class="event-row__badge">Event</span><span class="event-row__time">Through Sun, Jan 3</span></p>
    <h3 class="event-row__title">Holidays on the Plaza</h3>
    <p class="event-row__where">City of Tuscaloosa</p>
  </div>
  <div class="event-row__actions"><button class="event-row__button">+ Calendar</button></div>
</li>
```

**Effects:** no load animation and no movement. Mouse over tints a pill or button #f3f6f5 (the teal button darkens to
#115e59) and underlines a linked title. Keyboard focus is a 2px #0f766e outline.

```css
/* Events as calendar rows (#4387): a date block, what and where, then Tickets and + Calendar. Same type as the town banner
   and story cards (PlacePhotoHeader.css, StoryCard.css). Each kind of event has one tint, used on its badge and date block. */
.event-list {
  --ev-concert-bg: #e6f4f1;
  --ev-concert: #0f766e;
  --ev-civic-bg: #e8edf4;
  --ev-civic: #1e3a5f;
  --ev-community-bg: #f3ebf5;
  --ev-community: #6b3478;
  --ev-festival-bg: #eff1e1;
  --ev-festival: #55601c;
  --ev-sports-bg: #fbf0db;
  --ev-sports: #8a4f00;
  --ev-event-bg: #eef1f0;
  --ev-event: #374151;
}

.event-list__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.event-list__pill {
  padding: 6px 14px;
  border: 1px solid #d5dcd9;
  border-radius: 999px;
  background: #fff;
  font-size: 0.875rem;
  font-weight: 600;
  color: #374151;
}
.event-list__pill:hover { background: #f3f6f5; }
.event-list__pill[aria-pressed='true'] { border-color: #0f766e; background: #0f766e; color: #fff; }
.event-list__pill:focus-visible { outline: 2px solid #0f766e; outline-offset: 2px; }
.event-list__count { margin-left: auto; font-size: 0.85rem; color: #4b5563; }

.event-list__rows { border-top: 2px solid #111827; }

.event-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 0;
  border-bottom: 1px solid #e2e7e5;
}

.event-row__date {
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 58px;
  padding: 6px 0 5px;
  border: 1px solid #dfe5e2;
  border-top: 3px solid var(--ev-color, #0f766e);
  border-radius: 6px;
  background: #f8faf9;
  line-height: 1.1;
}
.event-row__month,
.event-row__weekday {
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase; /* the owner's mock-up, #4387; the source text stays "Apr", "Thu" */
}
.event-row__month { color: #0f766e; }
.event-row__weekday { color: #4b5563; }
.event-row__day {
  margin: 2px 0;
  font-family: Merriweather, Georgia, serif;
  font-size: 1.45rem;
  font-weight: 700;
  color: #111827;
}

.event-row__body { flex: 1; min-width: 0; }
.event-row__meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: 0; }
.event-row__badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--ev-bg);
  color: var(--ev-color);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase; /* the owner's mock-up, #4387; the source text stays "Concert" */
}
.event-row__time { font-size: 0.875rem; color: #4b5563; }
.event-row__title {
  margin: 4px 0 2px;
  font-family: var(--font-body);
  font-size: 1.1rem;
  font-weight: 700;
  line-height: 1.3;
  color: #111827;
  overflow-wrap: anywhere;
}
.event-row__title a:hover { text-decoration: underline; }
.event-row__where { margin: 0; color: #4b5563; }
.event-row__host { margin: 2px 0 0; font-size: 0.875rem; color: #4b5563; }

.event-row__actions { flex: none; display: flex; flex-direction: column; gap: 8px; width: 9.5rem; }
.event-row__button {
  display: block;
  width: 100%;
  padding: 7px 12px;
  border: 1px solid #c9d2ce;
  border-radius: 6px;
  background: #fff;
  font-size: 0.875rem;
  font-weight: 700;
  text-align: center;
  color: #111827;
}
.event-row__button:hover { background: #f3f6f5; }
.event-row__button--primary { border-color: #0f766e; background: #0f766e; color: #fff; }
.event-row__button--primary:hover { background: #115e59; }
.event-row__button:focus-visible,
.event-row__menu a:focus-visible,
.event-row__menu button:focus-visible { outline: 2px solid #0f766e; outline-offset: 2px; }

.event-row__calendar { position: relative; }
.event-row__menu {
  position: absolute;
  right: 0;
  z-index: 20;
  min-width: 13rem;
  margin-top: 4px;
  padding: 4px;
  border: 1px solid #d5dcd9;
  border-radius: 6px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14);
}
.event-row__menu a,
.event-row__menu button {
  display: block;
  width: 100%;
  padding: 8px 10px;
  border-radius: 4px;
  font-size: 0.9rem;
  text-align: left;
  color: #111827;
}
.event-row__menu a:hover,
.event-row__menu button:hover { background: #f3f6f5; }

.event-row[data-category='concert'] { --ev-bg: var(--ev-concert-bg); --ev-color: var(--ev-concert); }
.event-row[data-category='civic'] { --ev-bg: var(--ev-civic-bg); --ev-color: var(--ev-civic); }
.event-row[data-category='community'] { --ev-bg: var(--ev-community-bg); --ev-color: var(--ev-community); }
.event-row[data-category='festival'] { --ev-bg: var(--ev-festival-bg); --ev-color: var(--ev-festival); }
.event-row[data-category='sports'] { --ev-bg: var(--ev-sports-bg); --ev-color: var(--ev-sports); }
.event-row[data-category='event'] { --ev-bg: var(--ev-event-bg); --ev-color: var(--ev-event); }

/* Narrow: the buttons go under the words, lined up with them, side by side. */
@media (max-width: 560px) {
  .event-row { flex-wrap: wrap; gap: 12px 14px; }
  .event-row__body { flex-basis: calc(100% - 58px - 14px); }
  .event-row__actions { flex-direction: row; width: auto; margin-left: calc(58px + 14px); flex: 1 1 100%; }
  .event-row__actions > * { flex: 1; }
  .event-row__menu { left: 0; right: auto; }
}
```

## Topic pictures

![All topic pictures](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit-images/topic-pictures.jpg)

The 35 pictures are 400px wide, 16:9, named by subject. For the large size drop `-400` from the address.

| Subject | Address |
|---|---|
| airports | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/airports-400.webp) |
| animals | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/animals-400.webp) |
| arts | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/arts-400.webp) |
| bars-and-restaurants | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/bars-and-restaurants-400.webp) |
| bike-lanes | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/bike-lanes-400.webp) |
| budget-and-taxes | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/budget-and-taxes-400.webp) |
| buses | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/buses-400.webp) |
| chickens | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/chickens-400.webp) |
| city-hall | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/city-hall-400.webp) |
| construction | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/construction-400.webp) |
| data-centers | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/data-centers-400.webp) |
| events | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/events-400.webp) |
| fire-and-ambulance | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/fire-and-ambulance-400.webp) |
| gas-stations | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/gas-stations-400.webp) |
| health-care | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/health-care-400.webp) |
| housing | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/housing-400.webp) |
| laws | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/laws-400.webp) |
| libraries | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/libraries-400.webp) |
| nature | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/nature-400.webp) |
| parking | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/parking-400.webp) |
| parks | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/parks-400.webp) |
| public-meeting | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/public-meeting-400.webp) |
| public-safety | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/public-safety-400.webp) |
| recycling-and-trash | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/recycling-and-trash-400.webp) |
| roundabouts | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/roundabouts-400.webp) |
| schools | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/schools-400.webp) |
| shelters | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/shelters-400.webp) |
| shops-and-business | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/shops-and-business-400.webp) |
| solar-and-energy | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/solar-and-energy-400.webp) |
| sports-fields | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/sports-fields-400.webp) |
| street-cameras | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/street-cameras-400.webp) |
| streets-and-traffic | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/streets-and-traffic-400.webp) |
| swimming-pools | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/swimming-pools-400.webp) |
| water-and-sewer | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/water-and-sewer-400.webp) |
| zoning-and-land-use | [picture](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_app/public/story-photos/zoning-and-land-use-400.webp) |


- Choose by subject; `public-meeting` or `city-hall` when nothing fits. Don't repeat a picture in one row.
- They are AI illustrations that show no real place. Always show the credit: "AI illustration, CC0, via Google Gemini".
- `alt=""`: the words beside the picture say what it is about.
- Never use one as a photo of a real place, person or event.

## Words
Plain and neutral. Say what the record shows; never take a side on a measure, candidate, party or religion.

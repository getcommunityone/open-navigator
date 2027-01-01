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

1. A ring: 34px circle, 2px solid #0d9488, white inside, with "C1" in #0f766e, IBM Plex Mono, weight 700, 13px.
2. A 10px gap.
3. Two lines of text: "CommunityOne" (Playfair Display 700, 18px, #1c1917, letter-spacing -0.02em) over "Navigator"
   (Source Sans 3 600, 12px, #57534e, letter-spacing 0.02em).

```html
<div style="display:flex;align-items:center;gap:10px;color:#1c1917">
  <div aria-hidden="true" style="width:34px;height:34px;border-radius:50%;border:2px solid #0d9488;display:grid;place-items:center;font-family:'IBM Plex Mono',monospace;font-weight:700;font-size:13px;color:#0f766e">C1</div>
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

## Tag line (use these words exactly)

A nonprofit, nonpartisan navigator for your local government.

On Home it goes **under the header**, in a full-width pale strip: #f0fdfa with #115e59 words, bold, 15px (14px on a
phone), centred. An **Our mission** link follows it after a thin rule, and opens `/about#impact`. The strip scrolls away
with the page (#5516). On a narrow phone the words wrap to two lines on the left and the link stays on the right. The
footer has the same line and link on every page, on computers only ([#6028](https://github.com/getcommunityone/open-navigator/issues/6028)). Nothing goes above the logo.

## Browser tab and phone icons (the ring alone)
Files: `favicon.ico` (16, 32, 48, 64), `communityone_logo.svg`, `communityone_logo_64.png`, and on a white square for
phones `communityone_logo_192.png` and `communityone_icon_512.png`.

`communityone_logo_512.png` is the picture shown when someone shares a link to the site, and the logo search engines read. It
is the same picture as `communityone_icon_512.png`; change both together. Until January 1, 2027 it
showed the old logo, a bridge over water (#6031): don't bring that back.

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

## Search box (header, every page)

One rounded box, 1.5px #0f766e border, 42px tall: the words and a magnifier button. Since 30 December 2026
(#5817) there is no "All" list in front of the words. A chosen type shows there as one button ("Meetings ×", #ccfbf1 fill)
that takes it off.
Placeholder: "Search towns, meetings, officials…".

Clicking it opens a white panel under the box (on a phone, across the screen):

1. **"Search by type"**, with an "All" link on the right (no count on "All").
2. Type chips, in this order: Officials, Meetings, Events, Decisions, Towns, Topics, Nonprofits. Pale teal (#f0fdfa fill,
   #99f6e4 border, #115e59 text); the chosen one is filled #0f766e with white text. Each chip shows its live count for
   the active place from `GET /api/search?counts_only=true` (nationwide for Towns so it matches `/search?types=jurisdictions`;
   unavailable or timed-out counts are omitted, #5884).
3. A line, then **"Suggested searches"** and the place searched, with grey chips (#f5f5f4). The chips are topics we have
   stories for. Never invent a suggestion, a name or a number.
4. From two letters typed, what matches replaces the chips and the suggestions: the towns the words or the ZIP name
   (#5568), "Search all results for …", recommended questions, then matches, each labelled with its type.

It searches the reader's town when one is chosen, and the whole country otherwise (and on Maps). "Towns" always searches
everywhere.

## Navigation (same four everywhere)

Home, Reels, Your Town, Maps, in that order, with these standard icons. Never use "Feed" as a label.

- **Desktop (768px and wider):** tabs at the top, under the logo and search. Icon beside label, 15px. The current tab is
  #115e59 with a 3px #0f766e underline.
- **Phone:** a bar fixed to the bottom. Icon above label, 11px. The current item is #115e59 with a 3px #0f766e line on top.
- Other items are #44403c.

| Label | Icon | SVG |
|---|---|---|
| Home | Lucide `house` | `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>` |
| Reels | Lucide `clapperboard` | `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>` |
| Your Town | Lucide `map-pin` | `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/></svg>` |
| Maps | Lucide `map` | `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/><path d="M15 5.764v15"/><path d="M9 3.236v15"/></svg>` |

## Find your community (the place dialog)

Copied from the code on December 26, 2026.

### Changing location (must be obvious)

A location button is in the header of every page: teal pill outline, pin icon, the place name, then an underlined
"Change" (for example "Tuscaloosa, AL | Change"). With no place chosen it reads "Choose your town". Desktop: right end of
the tab row. Phone: its own row under the logo and search. It opens this dialog, which is then titled "Change your
location", with "Currently set to (your place). Enter another ZIP code, city or county to change it."

![Find your community dialog](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/docs/development/brand-kit-images/find-your-community.png)

### Words (use these exactly)

- Title: "Find your community", with a ✕ to close
- Under it: "Enter your ZIP code to see the meetings, votes, spending, and debates near you."
- Field label (pin icon): "Enter Your ZIP Code". Placeholder: "e.g. 90001"
- Under the field: "Just your ZIP — we'll find the city, county, and school district. Nothing stored."
- Main button (magnifier icon): "Find My Community"
- Second button (pin icon): "Use My Current Location"
- Links: "Don't know your ZIP? Search by city or county" and "Pick a state"

### How it behaves

1. ZIP is the first view. The field takes digits only, five at most.
2. "Find My Community" is faded and off until there are five digits.
3. A ZIP that covers more than one government asks which is home, in the same dialog. For 35401: "35401 crosses
   jurisdiction lines — which is home?" with "📍 Tuscaloosa" and "🌾 Outside city limits".
4. City or county view: label "Enter Your City or County", placeholder "e.g. Tuscaloosa, or Tuscaloosa County, AL",
   helper "Don't know your ZIP? Type a city or county — we'll find your community. Nothing stored."
5. "Pick a state" view: choose a state instead of a town.
6. The other views offer "← Use ZIP code instead" to go back.

### Look

- Page behind: black at 50%. Panel: white, 16px corners, 672px wide at most, centred.
- Title: Playfair Display 700, 24px, #0f766e. Text under it: 16px, #4b5563.
- Field: 50px tall, 1px #d1d5db border, 8px corners, letters spaced 0.12em.
- Main button: full width, 48px tall, #0f766e (hover #115e59) with white text, 8px corners, 50% opacity when off.
- Second button: full width, 44px tall, white, 2px #e5e7eb border, #115e59 text.
- Links: 14px, underlined, #0f766e, centred.

## Reels footer (dark, replaces the light one on Reels)

Reels is a black screen (#0c0a09), so nothing light sits under it. No link footer and no pale box.

- **Neutrality line:** same words, on #0c0a09, #a8a29e text, 11px, centred, 8px above and below.
- **Phone bottom bar:** #0c0a09 with a 1px #292524 line on top. Items #d6d3d1. The current item is white with a 3px
  #2dd4bf line on top.
- **Desktop:** the header and top tabs stay light; only the neutrality line under the clip is dark.

## Footer (every other page)

**On a phone** the footer has only Corrections, Privacy Policy, Terms of Service and the nonprofit line: no social icons and no other
links (owner, 1 January 2027, [#6028](https://github.com/getcommunityone/open-navigator/issues/6028)). The rest of this section is the computer footer.

The footer always includes:

- Chat & Contact
- Our mission
- Privacy Policy
- Terms of Service
- Data Provider Terms
- CommunityOne Navigator · a 501(c)(3) nonprofit · EIN 42-2467803 · Tuscaloosa, Alabama

White, with a 1px #e7e5e4 line above it. Links are 13px, weight 600, #57534e, underlined. The last line is 12.5px
#78716c, and "EIN 42-2467803" links to https://projects.propublica.org/nonprofits/organizations/422467803.

### Social icons and links

At the right of the footer's link row, in this order: 20px icons in 36px squares, #57534e, 4px apart, each opening in a
new tab.

| Network | Address |
|---|---|
| Instagram | https://www.instagram.com/getcommunityone/ |
| Facebook | https://www.facebook.com/getcommunityone |
| X (Twitter) | https://x.com/getcommunityone/ |
| LinkedIn | https://www.linkedin.com/company/getcommunityone |
| YouTube | https://www.youtube.com/@getcommunityone |
| Discord | https://discord.gg/uH6Dytek |

```html
<nav aria-label="CommunityOne on social media" style="display:flex;flex-wrap:wrap;gap:4px">
  <a href="https://www.instagram.com/getcommunityone/" target="_blank" rel="noopener noreferrer" aria-label="Instagram" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7.8 2h8.4C19.4 2 22 4.6 22 7.8v8.4a5.8 5.8 0 0 1-5.8 5.8H7.8C4.6 22 2 19.4 2 16.2V7.8A5.8 5.8 0 0 1 7.8 2m-.2 2A3.6 3.6 0 0 0 4 7.6v8.8A3.6 3.6 0 0 0 7.6 20h8.8a3.6 3.6 0 0 0 3.6-3.6V7.6A3.6 3.6 0 0 0 16.4 4H7.6m9.65 1.5a1.25 1.25 0 1 1 0 2.5 1.25 1.25 0 0 1 0-2.5M12 7a5 5 0 1 1 0 10 5 5 0 0 1 0-10m0 2a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"/></svg></a>
  <a href="https://www.facebook.com/getcommunityone" target="_blank" rel="noopener noreferrer" aria-label="Facebook" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M14 13.5h2.5l1-4H14v-2c0-1.03 0-2 2-2h1.5V2.14c-.326-.043-1.557-.14-2.857-.14C11.928 2 10 3.657 10 6.7v2.8H7v4h3V22h4v-8.5z"/></svg></a>
  <a href="https://x.com/getcommunityone/" target="_blank" rel="noopener noreferrer" aria-label="X (Twitter)" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-4.714-6.231-5.401 6.231H2.74l7.727-8.835L1.254 2.25H8.08l4.253 5.622L18.244 2.25zm-1.161 17.52h1.833L7.084 4.126H5.117L17.083 19.77z"/></svg></a>
  <a href="https://www.linkedin.com/company/getcommunityone" target="_blank" rel="noopener noreferrer" aria-label="LinkedIn" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6.94 5a2 2 0 1 1-4-.002 2 2 0 0 1 4 .002zM7 8.48H3V21h4V8.48zm6.32 0H9.34V21h3.94v-6.57c0-3.66 4.77-4 4.77 0V21H22v-7.93c0-6.17-7.06-5.94-8.72-2.91l.04-1.68z"/></svg></a>
  <a href="https://www.youtube.com/@getcommunityone" target="_blank" rel="noopener noreferrer" aria-label="YouTube" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31.5 31.5 0 0 0 0 12a31.5 31.5 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31.5 31.5 0 0 0 24 12a31.5 31.5 0 0 0-.5-5.8zM9.75 15.5v-7l6.5 3.5-6.5 3.5z"/></svg></a>
  <a href="https://discord.gg/uH6Dytek" target="_blank" rel="noopener noreferrer" aria-label="Discord" style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;color:#57534e"><svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M20.317 4.37a19.8 19.8 0 0 0-4.885-1.515.07.07 0 0 0-.074.035c-.21.375-.444.864-.608 1.25a18.3 18.3 0 0 0-5.487 0 12.6 12.6 0 0 0-.617-1.25.07.07 0 0 0-.074-.035A19.7 19.7 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.08.08 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.07.07 0 0 0 .084-.027 14 14 0 0 0 1.226-1.994.07.07 0 0 0-.041-.098 13.1 13.1 0 0 1-1.872-.892.07.07 0 0 1-.007-.117c.126-.094.252-.192.372-.291a.07.07 0 0 1 .076-.01 14.1 14.1 0 0 0 12.076 0 .07.07 0 0 1 .077.01c.12.099.246.198.373.292a.07.07 0 0 1-.006.117 12.3 12.3 0 0 1-1.873.891.07.07 0 0 0-.041.099 14.2 14.2 0 0 0 1.226 1.993.07.07 0 0 0 .084.028 19.8 19.8 0 0 0 6.002-3.03.07.07 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.06.06 0 0 0-.031-.028zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z"/></svg></a>
</nav>
```

## Neutrality line

On pages about legislation, ballot measures, candidates, places of worship or giving, show where a reader will see it:

> For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

## Fonts (Google Fonts)

```html
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;600;700;800;900&family=Source+Sans+3:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600;700&family=Merriweather:wght@700;800&family=Inter:wght@700&display=swap">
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

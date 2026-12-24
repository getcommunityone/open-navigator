---
title: Accessibility
description: The keyboard and screen-reader patterns the web app uses (skip link, focus ring, roving tabindex, keyboard maps, story screens, reduced motion) and how to run the automated WCAG 2.2 AA checks.
---

# Accessibility

The web app targets **WCAG 2.2 AA**. Every page can be used with the keyboard alone, and a screen reader hears
what changes. This page covers the patterns the app uses and how to run the checks that keep them working (#1146).

## Site-wide

- **Skip link.** `SkipLink` (`web_app/src/components/SkipLink.tsx`) is the first tab stop on every page. It
  stays off screen until it has focus, then moves focus to the page's `<main id="main-content">` (or the page's
  `<main>` when that id is absent). `Layout`, `HomeV9` and the
  not-found page each render one `<main>`. Pages inside `Layout` must not add a second one; use a `<div>`.
- **Focus ring.** `index.css` gives every interactive element a 2px teal `:focus-visible` outline. The rule is
  wrapped in `:where()`, so its specificity is zero and a component's own focus style still wins. Don't remove an
  outline unless you replace it with something just as visible.
- **No positive `tabindex`.** Only `0` (in the tab order) and `-1` (focusable from code) are allowed.
- **Icon-only controls have a name.** Give the button an `aria-label` and put `aria-hidden` on the icon. When a
  control also shows text, its `aria-label` must include that text (for example `"Tuscaloosa, location level"`),
  or leave the label off.
- **A control inside a heading is phrasing content, and its name is part of the heading's.** The place blank in the
  story and home titles ("What did [Alabama ▾] say?", `PlaceControl` with `variant="blank"`) is wrapped in a `<span>`,
  never a `<div>`, and has no `aria-label`: its name is the place it shows, so the heading reads as the sentence, not
  "Place, Alabama …". What it does comes from `aria-haspopup="dialog"` and a hidden hint ("Choose a place") referenced
  by `aria-describedby`, which a heading's name leaves out ([#1216](https://github.com/getcommunityone/open-navigator/issues/1216)).
- **Contrast.** Text is at least 4.5:1 against its background. The old light greys (`#8a958f`, `#a8a29e`) and the
  bright accents (`#0d9488`, `#059669`, `#ea580c`, `#2563eb`) fail as text colours. Use `#5f6b66`, `#78716c`,
  `#0f766e`, `#047857`, `#c2410c` and `#1d4ed8` instead. A lens pill darkens its accent for its text with
  `color-mix(in srgb, <accent> 70%, #000)`.
- **Target size.** Small controls, like the save bookmark, sit in a 24 x 24px button. The visible
  dot is an inner `aria-hidden` span.
- **Reduced motion.** With `prefers-reduced-motion: reduce`, `index.css` cuts animations and transitions to
  nothing and turns off smooth scrolling. Scripted scrolls check the same setting.

## Story maps

`useMapKeyboard` (`web_app/src/hooks/useMapKeyboard.tsx`) gives each box or dot map (`StoryStatesMap`,
`StoryDotMap`, `StoryCountyMap`) the same behaviour:

- The map's `<svg>` is **one tab stop** (`role="group"`, `aria-roledescription="map"`). Keyboard focus selects the
  page's scoped state, or the first area. A click or tap focuses the map and does not open that card (#1177).
- Moving the pointer off the map hides a card the pointer opened. A place the keyboard is showing stays until
  Escape or until focus leaves the map and its card (#1177).
- The ←/→ arrow keys move between areas from west to east (↑/↓ still scroll the page) (`westToEast`). Each move shows the area's quote card, as
  hovering does, and announces it through a polite live region, for example "Alabama: 12 meetings; …".
- Enter or Space opens that area's story, where the map has one. Escape hides the card. Moving focus off the map
  and its card hides the card too.
- Every map still has its **"Show data table"** disclosure, which lists the same numbers as plain table rows.

## Story screens

When the arrow keys page between screens in a data story (`DataStory`, `onSettled`), focus moves to the new
screen's heading, given `tabindex="-1"`. A screen reader then reads where you are. Tab goes on to that screen's
controls (Back, then Next in `ScreenNav`), and ←/→ keep paging, because a heading isn't a form control. The
floating Next (`FloatingNext`) is `aria-hidden` and out of the tab order, because it repeats the screen's own
Next button.

## Running the checks

Two kinds of automated check live in `web_app/e2e/a11y.e2e.ts`, run with Playwright (`web_app/playwright.config.ts`):

- **axe** (`@axe-core/playwright`) runs on `/`, `/stories/data-centers`, `/stories/guns` and `/search?q=fluoride`
  with the WCAG 2.0, 2.1 and 2.2 A/AA rules plus best practice. A check fails on any **serious** or **critical**
  violation.
- **Keyboard walks**: the skip link is the first tab stop, Tab plus the arrow keys pick Guns in the topic strip,
  the home map opens a state story from the keyboard, and the story screens page with the arrow keys and move
  focus to the heading.

The checks run against a dev server that's already up. CI runs the axe walk on the production build
(`vite preview`) with `A11Y_MOCK=1`, which answers every `/api` call in the browser so the walk does not need
the warehouse (#1177). The keyboard walks still need a live API.
In that mode every call but the topic list fails on purpose, so CI checks the pages' frame, headings, menus, maps and
"not available" states. Tiles and map colours filled with real data are only checked by a run against a local API.
With real data the data center story has about 14,000 elements, and a full scan can pass the 90-second limit on a busy
machine: run that page on its own with `--timeout 240000`.

A story that is missing, not published or could not load had no level-one heading; its message is now the heading. The
"Where do you stand?" sections of a story are named by that question and their own statement, so a screen reader can tell
them apart.
The axe walk waits for an `h1` before it scans. Home and the data center story fail on moderate violations
as well as serious and critical ones.

```bash
cd web_app
npx vite --port 5199 --strictPort &                 # or use the usual dev server on 5173
A11Y_BASE_URL=http://localhost:5199 npx playwright test --trace off
# CI / no warehouse:
# A11Y_MOCK=1 A11Y_BASE_URL=http://localhost:4173 npx playwright test e2e/a11y.e2e.ts --grep "axe:" --trace off
# Optional: A11Y_REPORT=/tmp/axe.json writes every violation (any impact) with example nodes;
# A11Y_EXAMPLES=200 includes more example nodes per rule.
```

`VITE_API_PROXY` points a second dev server at a different API, for example
`VITE_API_PROXY=http://localhost:8002 npx vite --port 5199`. The default is `http://localhost:8001`.

Test files end in `.e2e.ts`, so `npm test` (vitest) doesn't pick them up.

### Visitor journeys (#4392)

`web_app/e2e/journeys.e2e.ts` walks the 16 visitor journeys at 390 and 1280 px, checks for sideways scrolling at six widths,
and runs axe on the main pages. What each journey covers, and the last results: [Conversion coverage](./conversion-coverage.md).

Run it against a production build, since a dev server can break while it re-bundles mid-run:

```bash
cd web_app
npx vite build --outDir /tmp/journeys-dist --emptyOutDir
VITE_API_PROXY=http://localhost:8001 npx vite preview --outDir /tmp/journeys-dist --port 5195 --strictPort &
JOURNEY_BASE_URL=http://localhost:5195 JOURNEY_REPORT=/tmp/journeys.json npx playwright test journeys --trace off
```

The tests never send email or money. They block every request to Google Analytics and read the events the page queued
instead. Where this machine lacks a service, the test supplies that one answer and says so in its note.
`JOURNEY_EMAIL_LIVE=1` and `JOURNEY_GIVING_LIVE=1` turn that off for the email sign-up and giving switches.

## Text colours that are too pale ([#4275](https://github.com/getcommunityone/open-navigator/issues/4275))

On 17 December 2026 axe found text under 4.5 to 1 on the meeting, decision, state bill, question, topic, cause and money pages.
Every one is fixed. On the site's light pages use:

| Instead of | Use |
|---|---|
| `text-gray-400` | `text-gray-500` on white, `text-gray-600` on a grey chip |
| `#9bb8b8`, `#6b8a8a`, `#5d7d7d` | `#4f6f6f` |
| White on `green-500`, `amber-500`, `purple-500` or `gray-400` | White on the `700` (grey: `600`) |

`src/paleText.guard.test.ts` fails when one of the pale text colours comes back. The state map's dark tooltip is the one
exception, because the pale grey is the readable one there.

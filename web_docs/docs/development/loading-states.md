---
title: Loading states
sidebar_position: 71
description: The one loading kit every page uses while it waits, what a reader sees and when, how to word it, and which screens still have to move to it.
---

# Loading states

**The rule: every loading state uses the kit in `web_app/src/components/loading/`.** Don't write a "Loading…" line, a
spinner or a pulsing box of your own. A unit test (`loadingKit.guard.test.ts`) fails when a new file does.

On 15 December 2026 the owner called our loading states unacceptable and named two: the Batch jobs page, which showed one
grey line in an empty box, and the maps on the home page and in stories
([#3687](https://github.com/getcommunityone/open-navigator/issues/3687)). At that point 96 files had their own "Loading…"
text and 43 had their own spinner or pulse.

## What a reader sees

A loading page shows the shape of what is coming, in one grey, with one slow motion: a sweep of light across a box, or a soft
teal wave along a map's lines. If the wait lasts, a circular teal spinner appears with one line that says what is loading.

| Time | What shows |
| --- | --- |
| 0 to 200 ms | Only the space is held, so a fast load never flashes. A map's outline is the exception: it is real, so it shows as soon as it is ready |
| 200 ms | The grey shapes fade in and the motion starts |
| 0.8 s | One spinner and one line for the whole page: "Loading Georgia's meetings…". On a map they sit in a white card in the middle |
| The content arrives | It replaces the shapes in the same place |
| The load fails | At once: "The batch jobs could not be loaded right now." and **Try again** |

![The home page while it loads, before and after the kit](/img/loading/loading-home.png)

![A state on a phone while it loads, before and after the kit](/img/loading/loading-georgia-phone.png)

## Which one to use

| What is loading | Use | Example |
| --- | --- | --- |
| A map | `MapSkeleton` (in `components/stance/`) | `<MapSkeleton aspect={aspect} stateCode="GA" />` |
| A table | `TableSkeleton` | `<TableSkeleton what="the batch jobs" columns={HEADS} rowNames={STAGES} gridClass={COLS} rowHeight={63} />` |
| A list of cards | `CardsSkeleton` | `<CardsSkeleton what="the meetings" count={6} height={220} gridClass="grid gap-4 md:grid-cols-3" />` |
| A panel | `PanelSkeleton` | `<PanelSkeleton what="the votes" minHeight={160} />` |
| A chart | `PanelSkeleton` with no bars | `<PanelSkeleton what="the chart" minHeight={320} lines={0} />` |
| A whole page | `PageSkeleton` | `<PageSkeleton what="the story for Georgia" />` |
| A page's code | `LazyRouteBoundary` does it | `<LazyRouteBoundary name="Data stories">` |
| One number or word | `InlineSkeleton` | `<InlineSkeleton width="3ch" />` |
| A button at work | `busyProps` | `<button {...busyProps(saving, 'btn')}>Save</button>` |
| A load that failed | `LoadError` | `<LoadError what="the batch jobs" onRetry={refetch} />` |

Every loader is marked `data-loading` and `aria-busy`, so a script can wait until none is left.

## Words

- `what` is a plain noun phrase a reader would use: "the batch jobs", "the meetings". Never a table, an endpoint, a
  component or a route name.
- The kit writes the sentence. Use "…", not "...". Never a bare "Loading…", "Searching…" or "Retry".
- "—" means there is no number. It never means the number is still coming: that is a bar.

## Never show while loading

- A made-up number, name or chart shape. The only words in a placeholder are ones the code already knows, such as a table's
  headings or the pipeline's stage names.
- A part-filled bar, which reads as progress.
- A claim. "Not enough recorded meetings in Georgia discuss data centers yet" showed on the home page before anything had
  loaded; `BasisLine` now takes `pending` and says nothing until the counts are in.
- A skeleton over content that is already there. A refresh keeps the old content.

## Maps

- **The outline comes first**: every state, or the drilled state's counties. Pass `stateCode` on a state's map, or the reader
  sees the whole country first.
- **The grey is stone (`#d6d3d1`), not teal.** A pale teal is almost the first step of the meetings shading, so a loading map
  would look like a map where every state has a few meetings.
- **The wave colours the lines, never the shapes.** A teal band crosses the state or county borders. A filled shape would read
  as data.
- **The spinner and its line sit in a white card in the middle of the map**, never straight on the shapes.
- **`reserve` holds the room the finished home map needs** for its controls and key above, and its notes below. The sizes are
  in `MapSkeleton.css`. They were measured on the finished home page for data centers on 15 December 2026, at 1440 and
  390 px wide:

| View | Above the map | Below the map |
| --- | --- | --- |
| National, 1440 px | 166 px | 64 px |
| Georgia, 1440 px | 132 px | 64 px |
| National, 390 px | 186 px | 84 px |
| Georgia, 390 px | 145 px (measured again on 16 December) | 105 px |

When a question's reading can't be loaded, the national map draws with fewer controls and ends up higher than the room held.
Other topics may also differ a little. Stories don't reserve room yet, because their pages did not finish loading when we
measured.

## Motion and screen readers

- One background motion, the sweep or the wave, and one spinner. Under reduced motion the sweep, the wave and the fade are gone
  and the spinner stands still, but the 200 ms wait stays.
- The spinner (`Spinner.tsx`, Tailwind's `animate-spin`) comes with the words, never alone and never twice on a page. The guard
  test lets only that file use it.
- One voice: `LoadingStatusProvider` (in `main.tsx`) holds the page's only spoken status. With several loaders on a page, the
  oldest one speaks and shows the slow line. When it finishes, the next takes over without being read out again.

## No jumps

Give a loader the size of what replaces it: `height`, `minHeight`, `rowHeight` and `aspect` are there for that. The home map
may move 8 px at most when it arrives. With the app running, the first command checks every rule on this page that a browser can see. The second needs the API
too, and checks the 8 px:

```bash
cd web_app
node e2e/loading-states.check.mjs --base http://localhost:5173
node e2e/loading-states.check.mjs --base http://localhost:5173 --arrive
```

## What isn't loading

A small green dot that pulses beside "connected" or "Live update" says something is live. It stays.

## Why this design

Three designs were compared. **Shape first** (chosen) shows the real shape with a motion you can see. **Quiet** had the best
wording and screen-reader rules, which we kept, but its still box looks stuck, the fault the owner named. **Mist** had the
white chip and the guard test, which we kept, but its teal matches a real data shade.

On 16 December 2026 the owner asked for something more attractive than grey shapes and for a circular Tailwind spinner. The
spinner card and the teal wave are that change, and the words now come at 0.8 seconds instead of 2.5. We added no library:
the skeletons in shadcn/ui, MUI and react-loading-skeleton are plain grey boxes, and none draws a map.

## What is left

This change moved the home page, the story maps and page loaders, the Batch jobs page, the admin sign-in check and the route
loader. The rest moved in batches, one pull request each, under #3687. `STILL_TO_MOVE` in `loadingKit.guard.test.ts` is now
empty, so the guard test rejects any new bare `Loading…`, spinner or pulse outside `components/loading/` (and the live status
dots in `LIVE_DOTS`).

| Batch | Screens |
| --- | --- |
| 1, the rest | Home: story lenses, nonprofit grants, companies, the data stories list |
| 2 | Story panels and charts: **done** (`DecisionCardList`, `FollowTheMoney`, `MeetingCardList`, `MoneyGameModal`, `SocialStats`, `TopicMeetingList`, `KpiDrill`, `StoryVoteScreens`, `ThisWeek`, `TopicStory`, plus `AddressLookup`, `ClaimProfile`, `FollowButton`, `FollowTargetButton`, and `utils/dataStory.ts`) |
| 3 | Location layers and other maps: cameras, health centers, sites, jurisdictions, the data explorer map (`PolicyMap` moved in batch 2) |
| 4 | Place, person, organization, bill, grant and decision pages: **done** (`BillDetail`, `BodyDetail`, `DecisionDetail`, `EventBillDetail`, `GrantDetail`, `OrganizationPage`, `PersonDetail`, plus `MeetingBillLinks`) |
| 5 | Search and browse: **done** (`JurisdictionsSearch`, `Nonprofits`, `PeopleFinder`, `PolicyMap`, `PolicyQuestionPage`, `PolicyQuestionsPage`, `UnifiedSearch`) |
| 6 | Meeting and document viewers: **done** (`MeetingByVideo`, `MeetingChat`, `MeetingCompare`, `MeetingDetail`, `MeetingDocuments`, `OpenPublicaMeeting`, `OpenPublicaTranscript`) |
| 7 | Admin pages that stay in this repo (the others move to agile-navigator first): **done** (`DataSourcesPanel`, `ApplicationLinksAdminPage`, `BatchDiscoverMissesPage`, `FacebookMeetingsAdminPage`, `LighthouseReportPage`, `MeetingKindsAdminPage`, `ReadReviewPage`) |
| 8 | Data explorer tables |
| 9 | Legacy routes (`/home-original`, dashboard, heatmap and others): retired in #4211, each old address redirects (`web_app/src/data/oldPageRedirects.ts`) |

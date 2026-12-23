---
title: Home page UX grading cycle
description: "How we grade the home page map and its state drill-down: six views, a fixed A–D rubric, strict calibration, and fix rounds that remove before they add."
---

# Home page UX grading cycle

Issue: [#3606](https://github.com/getcommunityone/open-navigator/issues/3606). The owner set these rules on
2026-12-09, after scores fell in round 22 because elements were added faster than they were removed. Without a fixed
rubric, a score change could simply mean a different judge.

Run one round with `/ux-grade` (`.claude/commands/ux-grade.md`). Any agent can run it as a subagent. A grading round
only scores; it never edits code.

## The views

Each view is the first screen only, on the real API. Screenshots come from `web_app/e2e/ux-grade-shots.mjs`.

| View | Screen | Page |
| --- | --- | --- |
| D1 | Desktop 1440 × 900 | National map, `/` |
| D2 | Desktop | State and city drill-down, `/?state=AL&city=Tuscaloosa` |
| D3 | Desktop | State drill-down, `/?state=AL` |
| P1 | Phone 390 × 844 | National map |
| P2 | Phone | State and city drill-down |
| P3 | Phone | State drill-down |

Rounds 1 to 39 used D1, D2, P1 and P2 (then named the four views). D3 and P3 were added in round 40.

## Screenshot change report (#4126)

Between grading rounds, `web_app/e2e/ux-change-report.mjs` shows what changed since the last look. It runs against the
local or dev site, never the public communityone.com. It takes six full-page screenshots, compares each with the previous
run, and writes one page to review:

- the views: the home page, the state drill-down and the town page, on desktop (1440 × 900) and phone (390 × 844);
- changed areas boxed in red, with the share of the screen that changed;
- the visible lines of text that are new or gone, so a number that moved shows up as words;
- any view that failed (page didn't open, "The map could not be loaded", still loading after 60 s, or a page error),
  flagged at the top.

```bash
cd web_app
node e2e/ux-change-report.mjs http://localhost:5173 ../.playwright-mcp/changes              # AL and Tuscaloosa
node e2e/ux-change-report.mjs http://localhost:5173 ../.playwright-mcp/changes --state GA --city Atlanta
# open ../.playwright-mcp/changes/latest.html
```

- **Output:** each run goes in `<outdir>/<UTC stamp>/` (`<view>.png`, `<view>.diff.png`, `<view>.txt`, `<view>.json`,
  `report.html`), and `<outdir>/latest.html` points at the newest run.
- **The first run** has nothing to compare against, so it only saves the baseline.
- **What counts as changed:** a view is "changed" when at least `--threshold` percent of its pixels moved (default
  `0.5`).
- **Noise:** before each screenshot, the script scrolls the page and waits for every image, so a thumbnail that hadn't
  loaded yet doesn't count as a change. Two runs with nothing changed score 0.0% on every view.
- **Browser version:** if the installed Chromium doesn't match the project's Playwright version, set
  `PLAYWRIGHT_CHROMIUM_PATH` to a Chromium binary.

**Every 2 hours.** Either:

- run `/loop 2h` in Claude Code on the machine serving the site, with a prompt that runs the command and summarises
  `latest.html`; or
- add a crontab line in WSL, for example
  `0 */2 * * * cd ~/projects/open-navigator/web_app && node e2e/ux-change-report.mjs http://localhost:5173 ../.playwright-mcp/changes >> /tmp/ux-change-report.log 2>&1`.

## Scoring

Score each view **from its screenshot only**, on four axes, each 1 to 10. The view's score is their average.

| Axis | Question |
| --- | --- |
| A Clarity | Does a stranger get what this page answers? |
| B Readability | Text size, contrast, plain words. |
| C Map | Is the map legible and meaningfully coloured, with a colour key on the first screen? |
| D Layout | Clutter and hierarchy; is anything covering something else or cut off? |

Anchors:

- **9**: a stranger gets it in 5 seconds and there's nothing to delete.
- **8**: clear, with 1 or 2 small flaws.
- **7**: clear but cluttered, or one real flaw.
- **6**: you have to hunt for the answer.

### Calibration: score strictly

In round 27 our scores ran 1.0 to 1.8 points above the owner's three outside judges. Score against everything visible
in the viewport, edges included. These always cost points:

- anything cut off at the bottom edge, including the "What happens next" captions;
- any "Loading…";
- small grey 12 px lines;
- a legend that repeats the question text;
- a card covering the map;
- a phone first screen with no colour key;
- a topic chip clipped (for example to "H").

If the owner's score for a view differs from ours by more than 0.5, their notes become the next round's problem list.

### Rules every view must keep

- Home opens with the Find your town block, or the reader's own town, and the map comes next (owner, 2026-12-16, #4138;
  this replaced the phone map taking 45% of the first screen). On desktop the map still starts on the first screen for `/`
  and `/?state=AL`. On a phone, `mapTop` goes down or stays the same each round (round 41: 910 px).
- Between that block and the map, only: the headline, one sentence of context, the Start button and the map controls.
- Every fact appears once per view.
- On desktop the numbers card stays, with its KPI rows, on every view (`AGENTS.md`, #2630).
- Every map has a takeaway title and a colour legend ([chart title and legend rule](chart-title-and-legend-rule.md)).
- The scope label matches the active place (`web_app/CLAUDE.md`).

## Fix rounds

- A fix is a **removal**, a **merge** of two elements into one, or a **re-layout**. No new elements, except ones the
  rules above require (a scope label, a legend).
- Never ship a round in which any view scores lower. Compare before and after images of every view.
- Only one agent works on the home page at a time.
- Each round gets one issue, one branch `fix/<issue>-round<N>-home-polish`, and one pull request with the before and
  after images and the A–D table.
- Report a round as "Round N: before → after per view, PR, what was removed".
- Stop when every view reaches 9, or when what's left needs data or an API change. Those become `action-item` issues.

Screenshots for each round go in `.playwright-mcp/r<N>/` (not in git).

## Rounds

| Round | Date | D1 | D2 | D3 | P1 | P2 | P3 | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 40 | 2026-12-14 | 5.3 | 6.5 | 6.5 | 6.8 | 6.0 | 6.0 | Grade only. D1's map was still loading, but the machine was heavily loaded (home API calls took 15–36 s), so re-grade D1 when it is idle. Phone mapTop 442–470 px, all above target. |
| 41 | 2026-12-23 | 6.3 | 7.0 | 6.3 | 6.3 | 6.5 | 5.8 | #5101. Before: 4.5, 6.5, 4.5, 5.5, 6.0, 4.8. The Find your town block had pushed the map off the first screen. Words and ZIP box now sit side by side, and the three section links no longer repeat the phone's bottom bar. mapTop: D1 902 to 652, D3 886 to 637, P1 1,242 to 910, P3 1,254 to 922. Graded under load (about 8 to 12). |

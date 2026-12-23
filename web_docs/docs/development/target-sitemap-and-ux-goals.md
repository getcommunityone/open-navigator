---
title: Target sitemap and unattended UX goal loop
description: Owner-approved A–G information architecture, navigation contract, and the two-lane Antigravity (UX) / Claude (data) autonomous loop (#5104).
---

# Target sitemap and unattended UX goal loop

Issue: [#5104](https://github.com/getcommunityone/open-navigator/issues/5104). Approved by the owner on 2026-12-23 after round 41 showed that pixel-level UX rounds could not fix structural navigation flaws.

## Approved IA decisions (A–G)

| # | Area | Decision |
| --- | --- | --- |
| A | **Top navigation bar** | `Your Town` · `Topics / Stories` · `Maps / Explore` · `Search` · `Sign in`. The account button holds authentication and signed-in account controls only. |
| B | **Topic pill strip** | Clicking a topic pill **always** navigates to `/stories/:id` (never scroll-jumps down `/` into `#data-stories`). |
| C | **Home (`/`) above the fold** | Compact one-line headline + inline town finder → **interactive map visible on the first screen** (`1440 × 900`). Drop the duplicate 3-column section links from `<HomeHero />`. |
| D | **Town front page** | Keep the `Top stories` + `Coming up` layout. Do not repeat the same generic chamber placeholder image across consecutive `Coming up` cards. |
| E | **Account (`Sign in` / `Register/Login`) menu** | Move `Explore` / Data Explorer to the top nav. Move `Newsletters`, `Your alerts`, and `Chat & Contact` to the footer (and profile/settings once signed in). |
| F | **Pro/con side colors** | `SidesBlock` ("What was said for" / "What was said against") uses the same green/teal (`BOX_COLORS.for`) and red (`BOX_COLORS.against`) tokens as the map. |
| G | **Legacy / overlapping routes** | `/stories/:id` is the canonical topic destination. Fold or redirect overlapping entry points while keeping old URLs working. |

## Two-lane autonomous split

To prevent merge conflicts and use both subscriptions cleanly:

| Lane | Tool | Owns | Does not touch |
| --- | --- | --- | --- |
| **Lane A: UX & Navigation** | Antigravity (`agy -p`, built-in browser/vision) | `web_app/`, `ux-friction`, UX goal files | `packages/`, `scripts/` ingestion, `dbt/` |
| **Lane B: Data scanning & backend** | Claude Code (`claude -p` / cloud sessions) | `packages/`, `scripts/`, `dbt/`, `bug` & data `action-item` issues | `web_app/` layout/UX |

Each lane runs in its own linked git worktree off `origin/main`. Cross-model checking happens read-only: `claude -p` acts as the second independent critic on Antigravity's UX screenshots each round.

## Non-blocking goal loop

`scripts/maintenance/ux_goal_loop.py` runs bounded rounds without waiting for the owner:

1. **Snapshot:** captures views with `web_app/e2e/ux-grade-shots.mjs` (or a configured capture command).
2. **Dual-model grade:** invokes `agy -p` (with `--output-format json --json-schema goals/ux-grade.schema.json`) and `claude -p` independently in parallel on the same round screenshots.
3. **Async steering check:** reads any new comment left by the owner on the goal's GitHub issue since the last round. If none exist, the loop continues immediately.
4. **Stop rules:** stops when the median score hits `target_score` (9.0), when `plateau_rounds` consecutive rounds show no gain, or when `max_rounds` is reached.
5. **Fix (optional `--fix`):** runs `agy -p --mode auto` inside the isolated UX worktree to address the highest-cost consensus issue.
6. **Notify:** sends a non-blocking `core_lib.notify.ntfy.result(...)` message over Tailscale with the score delta, private Drive screenshot URL (when reachable), and link to the goal issue (plus Remote Control instructions if enabled). Escalates with `needs_you(...)` only on hard stops, plateaus, or target reached.

## Running unattended from WSL

Verified on WSL (`agy 1.5.31` and `claude 2.1.352`):

```bash
# Optional: enable web/mobile Remote Control for checking in between rounds
agy remote-control start

# Dry run (verifies config, steering fetch, and command wiring without calling models)
.venv/bin/python scripts/maintenance/ux_goal_loop.py --goal goals/site-nav-ux.json --issue 5104 --dry-run

# Grade-only round (dual-model panel, no code edits)
.venv/bin/python scripts/maintenance/ux_goal_loop.py --goal goals/site-nav-ux.json --issue 5104 --grade-only --max-rounds 1

# Autonomous loop (grade → fix in worktree → ntfy → continue)
.venv/bin/python scripts/maintenance/ux_goal_loop.py --goal goals/site-nav-ux.json --issue 5104 --fix --worktree /path/to/ux-worktree
```

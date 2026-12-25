---
title: "Design system and UI architecture decisions"
sidebar_label: "Design system decisions"
description: "Settled decisions: keep Muse Wonder visual tokens, adopt Radix primitives for interactive widgets, lock navigation and vocabulary, and enforce a Tier-1 Playwright gate."
---

# Design system and UI architecture decisions

Recorded from the December 2026 UX review and prototype iterations (issue #5190). This page is the source of truth so future sessions do not reinvent colors, fonts, navigation labels, or interactive widgets.

## 1. Visual tokens: keep Muse Wonder (locked)

We keep the visual tokens from the retired Muse Wonder lab (`web_docs/docs/development/archive/muse-wonder-design-system.md`), already active in `web_app/tailwind.config.js`:

- **Typography:**
  - `font-display`: `Playfair Display`, Georgia, serif (headings)
  - `font-sans`: `Source Sans 3`, system-ui (UI and body)
  - `font-mono`: `IBM Plex Mono`, monospace (eyebrows, dates, data labels)
- **Colors:**
  - Primary / brand teal: `#0f766e` (`primary-600`, WCAG AA 5.5:1 with white text)
  - Hover / dark teal: `#115e59` (`primary-700`)
  - Soft wash: `#f0fdfa` (`primary-50`)
  - Ink: `#1c1917` (`stone-900`)
  - Secondary / muted: `#57534e` (`stone-600`)
  - Hairlines: `#e7e5e4` / `#e7e0d4`
  - Against stance: `#b91c1c` (strictly for "against" stance indicators)
  - Census / neutral data blue: `#1d4ed8` / `#2563eb` (never means a side)
- **Logo:** existing `CommunityOne Navigator` assets in `web_app/public/`.

Third-party skills or component libraries (e.g. `shadcn/ui`, `ui-ux-pro-max-skill`) must **never** override these tokens, fonts, or logos.

## 2. Interactive primitives: Radix UI (`shadcn/ui` pattern)

Do not hand-roll hover bridges, focus traps, `Escape` closing, ARIA tab roles, or accordion keyboard handling. Use the four thin wrappers in `web_app/src/components/ui/`:

| Primitive | File | Replaces |
|---|---|---|
| Popover | `src/components/ui/popover.tsx` | Hand-rolled Browse flyouts and hover cards |
| Dialog | `src/components/ui/dialog.tsx` | Hand-rolled sign-in / email signup modals (`aria-modal`, focus trap, `Escape`) |
| Tabs | `src/components/ui/tabs.tsx` | Hand-rolled `tablist` bars (`role="tab"`, `aria-selected`, arrow-key navigation) |
| Accordion | `src/components/ui/accordion.tsx` | Hand-rolled expandable vote/decision rows (`aria-expanded`) |

All wrappers reuse existing `clsx`, `lucide-react`, and Muse Wonder Tailwind tokens — no extra styling framework or separate theme file.

## 3. Navigation, scroll flow, and locked vocabulary

- **Changed 2026-12-23 (owner, #5243):** the top menu is your town and National, with Search and Sign in; data stories sit
  under National. See [New layout, step by step](new-layout-plan.md). The line below is the earlier decision.
- **Top navigation (locked):** `Your Town` · `Data Stories` · `Search` (+ auth-only account / `Register/Login`).
- **Scroll architecture:**
  - `/` (**Search front door**): short and focused — search input, live filters, live results, `Try a search`, single-row split-pill `Browse` menus, and `Our Town Weekly`. No long data-centers wall beneath it.
  - **`Your Town` (`/town`):** single-page vertical scroll with quick-jump tabs (`scroll-margin-top` so sticky headers never overlap headings).
  - **`Meeting Details` (`/meetings/:id`):** single-page vertical scroll (Summary → per-meeting `Discussion breakdown` (that meeting only, never on the town or home pages, #5280) → Decisions → Public comments → Bills, alongside video and searchable transcript).
  - **`Data Story` (`/stories/:id`):** single-page scroll with a **6-step sticky anchor nav** (scroll-spy). Avoid long 16-step duplicate bars.
- **Consistent labels:**
  - Use **`Topics`**, never `issues`.
  - Card badges on Data Stories always say **`Public meetings`** (plus optional mapped-site badge such as `2,237 sites`, `Cameras`, `Shelters`, `Job centers`). Do not mix `Meetings & comments` vs `Public meetings`.
  - Comment stance rows always state the noun (for example `1,694 meetings where speakers took a side: 172 mostly for · 1,522 mostly against`), never bare `172 for`.
  - Map view toggle uses one plain word per side: **`Comments`** | **`Locations (n)`**.
  - Reserve **`Decisions`** strictly for recorded votes and outcomes.
  - One consistent email product name: **`Our Town Weekly`**.

## 4. Neutrality, privacy, and honest data

- Pages covering legislation, ballot measures, candidates, places of worship, or giving display `NEUTRAL_LINE` (`web_app/src/utils/neutralLine.ts`) directly on the page.
- Private residents are shown as `First L.` only — never street addresses or home locations next to a person's name.
- Bars must be scaled honestly to `0%–100%` (or clearly labeled axis) and counts must match across every view.
- Unmatched searches show an explicit empty state, never unrelated fallback results.

## 5. Quality gate (Evaluator-gated loop)

Use a two-tier loop outside chat when iterating on UI:

1. **Tier 1 (deterministic, mandatory, runs first):** `web_app/e2e/tier1-gate.check.mjs` checks `1440×900`, `768×900`, and `390×844` for zero horizontal overflow, zero header collisions, zero broken images, zero console/page errors, and `NEUTRAL_LINE` presence.
2. **Tier 2 (cross-model read-only critic):** a separate reviewer model scores the diff/screenshots with structured JSON (`overall_score`, `blocking_defects`, `top_fixes`). Never let the authoring model self-grade its own changes.
3. **Escalation caps:** stop and alert via `ntfy` on 3 consecutive identical failures, auth/billing/rule blocks, or hitting the iteration cap.

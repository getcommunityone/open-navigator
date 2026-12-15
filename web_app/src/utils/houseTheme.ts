import type { CSSProperties } from 'react'
import { DEFAULT_THEME_ID, themeById } from './folioThemes'

/**
 * The CommunityOne Navigator house theme, read from `folioThemes.ts` (the same theme the Matrix map defaults to). The data stories hub,
 * the Data Center Story and the Data Center Challenge apply its custom properties on their `.folio` wrapper, so links, buttons,
 * bars, dots and the reveal bars all take their colours from it and no hex value is copied into the stylesheet.
 */
export const HOUSE_THEME = themeById(DEFAULT_THEME_ID)

/**
 * The one colour of a chart with a single series (#1687, rule a): navy, the first group colour. A one-series chart never
 * draws in the stance teal, which means "Spoke for" on the map above it. Set as `--series` on the `.folio` wrapper.
 */
export const SERIES_COLOR = '#36489F'

/**
 * A real green for "for" (owner, 2026-12-14, #3566: "meaningful red and green"). It replaced the house teal, which is the
 * site's accent colour (links, buttons) and read as a brand colour rather than a side. 5.0:1 on white. `BOX_COLORS.for`.
 */
export const STANCE_GREEN = '#15803D'

/** Inline custom properties for the `.folio` wrapper. */
/** `--for` is the stance green (`BOX_COLORS.for`), so tone charts draw "for" and "approved" as the map does (#3566). */
/** `--no-side` is the plum of "Spoke, no side" (`BOX_COLORS.neutral`), so tone charts and the stylesheet draw it as the map does (#1674). */
export const HOUSE_STYLE = { ...HOUSE_THEME.vars, '--no-side': HOUSE_THEME.seg[6]!, '--for': STANCE_GREEN, '--series': SERIES_COLOR } as unknown as CSSProperties

/**
 * Group colours for every chart that is not about a stance: navy, amber, blue, ochre, light blue, slate, in this order. The
 * stance hues (teal "Spoke for", red "Spoke against", plum "Spoke, no side") and their tints are reserved for stances
 * (`BOX_COLORS`, #1674), so a colour on a page means one thing; this list holds none of them. Groups beyond the sixth reuse
 * the list; each group also has its own heading. Amber and slate are the theme's own `seg[1]` and `seg[4]`.
 */
export const GROUP_COLORS: readonly string[] = [SERIES_COLOR, HOUSE_THEME.seg[1]!, '#3F7FD0', '#B07A12', '#7DB0F0', HOUSE_THEME.seg[4]!]

/**
 * One colour per concern (#1139), fixed by the concern rather than by its place in the list, so water is the same colour in
 * every state and nationally. The order follows the national ranking; the seventh is a warm grey so no two concerns share a
 * colour and none takes a stance hue (#1674). A concern outside this list falls back to the neutral.
 */
const CONCERN_ORDER = ['traffic', 'water', 'land', 'noise', 'pollution', 'taxes', 'electricity'] as const
export const CONCERN_COLORS: readonly string[] = [...GROUP_COLORS, '#8C8377']

/** The fixed colour of a concern key. */
export function concernColor(concern: string): string {
  const i = (CONCERN_ORDER as readonly string[]).indexOf(concern)
  return i >= 0 ? CONCERN_COLORS[i]! : (HOUSE_THEME.seg[8] ?? HOUSE_THEME.neutral)
}

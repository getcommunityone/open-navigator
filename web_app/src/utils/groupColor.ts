import { stanceGroupColor } from '../components/home/storyColors'
import { GROUP_COLORS } from './houseTheme'
import { SITE_STATUS_COLORS } from './screenBoxes'
import { PHASE_LABEL } from './siteTimeline'

const STATUS_BY_NAME: Record<string, string> = {
  ...Object.fromEntries(Object.keys(SITE_STATUS_COLORS).map((k) => [k.toLowerCase(), SITE_STATUS_COLORS[k]!])),
  ...Object.fromEntries(Object.entries(PHASE_LABEL).map(([phase, label]) => [phase, SITE_STATUS_COLORS[label]!])),
}

/** The colour fixed to an entity (a stance, then a site status) by its key or label, or null when it has none. */
export function fixedGroupColor(keyOrLabel: string | null | undefined): string | null {
  if (!keyOrLabel) return null
  // A label may carry a note or a count in brackets ("Cancelled (per the source)", "Operating (75)"): the status is the same.
  const name = keyOrLabel.replace(/\s*\([^)]*\)\s*$/, '').trim().toLowerCase()
  return stanceGroupColor(keyOrLabel) ?? stanceGroupColor(name) ?? STATUS_BY_NAME[name] ?? null
}

/**
 * The colour of a chart group (#1674): its entity's fixed colour (stance, then site status) when it has one, else the
 * `GROUP_COLORS` entry for its rank. A new entity palette is added here, once. A rank colour that a fixed colour in the
 * same chart already uses is skipped when `taken` lists it.
 */
export function groupColor(keyOrLabel: string | null | undefined, index: number, alt?: string | null, taken: readonly string[] = []): string {
  const fixed = fixedGroupColor(keyOrLabel) ?? fixedGroupColor(alt)
  if (fixed) return fixed
  const n = GROUP_COLORS.length
  for (let k = 0; k < n; k++) {
    const c = GROUP_COLORS[(index + k) % n]!
    if (!taken.includes(c)) return c
  }
  return GROUP_COLORS[index % n]!
}

/**
 * Colours for a whole chart's groups, in order: a fixed entity colour first, then the colour the group already carries from
 * its chart spec (a concern's own colour), then a rank colour, skipping any colour another group in the chart already has.
 */
export function groupColors(items: ReadonlyArray<{ key?: string | null; label?: string | null; color?: string | null }>): string[] {
  const fixed = items.map((it) => fixedGroupColor(it.key) ?? fixedGroupColor(it.label) ?? it.color ?? null)
  const taken = fixed.filter((c): c is string => c != null)
  let rank = 0
  return fixed.map((f) => f ?? groupColor(null, rank++, null, taken))
}

/**
 * The colour of a tone-coloured mark (an outcome or a side), shared by the chart that draws it and the key that names it
 * (#1409). Mirrors the `.sc-tone-*` rules in stance/storyCharts.css; both read the same CSS variables.
 */
export const TONE_COLOR: Record<string, string> = {
  approved: 'var(--for, #15803D)', // the map's green, as "Spoke for" (#3566)
  for: 'var(--for, #15803D)',
  denied: 'var(--magenta)', // the map's red, as "Spoke against" (#1674)
  against: 'var(--magenta)',
  tabled: 'var(--ink-3)',
  moratorium: 'var(--vermilion)', // amber: a pause
  mixed: 'var(--no-side, #8E6C9E)', // plum, as "Spoke, no side" on the map
  no_action: 'var(--neutral-data)',
  no_side: 'var(--neutral-data)',
}

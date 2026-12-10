import type { LegendItem } from '../chart/ChartFrame'

/** The grey rows that wait in "How to read this map" when sides are drawn: the meetings ramp and "didn't come up" (#2207). */
const GREY_ROWS = new Set(['meetings', 'empty', 'quiet'])

/**
 * The state county map's key, split in two (#1840, owner 2026-12-04): when the map draws sides (against, for,
 * neutral), the grey "came up at meetings, no side known" ramp moves out of the key into the collapsed "How to read this
 * map" panel, so the key shows only the sides.
 * The "didn't come up" row goes with it (#2207). When the grey ramp is the map's only colour scale, it stays in the key.
 */
export function splitCountyKey(items: readonly LegendItem[], anySide: boolean): { key: LegendItem[]; reading: LegendItem[] } {
  if (!anySide) return { key: [...items], reading: [] }
  return {
    key: items.filter((i) => !GREY_ROWS.has(i.key)),
    reading: items.filter((i) => GREY_ROWS.has(i.key)),
  }
}

/**
 * #2952: with sides drawn, counties with no side shade by their meetings, so the one grey "Unknown" row gives way to the
 * meetings ramp in the key (from the same constant the fill uses). No ramp row (no such county has meetings): unchanged.
 */
export function withNoSideMeetings(split: { key: LegendItem[]; reading: LegendItem[] }, ramp: readonly LegendItem[]): { key: LegendItem[]; reading: LegendItem[] } {
  if (ramp.length === 0) return split
  return {
    key: [...split.key.filter((i) => i.key !== 'unknown'), ...ramp],
    reading: split.reading.filter((i) => i.key !== 'unknown'),
  }
}

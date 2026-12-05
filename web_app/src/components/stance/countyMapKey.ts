import type { LegendItem } from '../chart/ChartFrame'

/**
 * The state county map's key, split in two (#1840, owner 2026-12-04): when the map draws sides (against, for,
 * neutral), the grey "came up at meetings, no side known" ramp moves out of the key into the collapsed "How to read this
 * map" panel, so the key shows only the sides. When the grey ramp is the map's only colour scale, it stays in the key.
 */
export function splitCountyKey(items: readonly LegendItem[], anySide: boolean): { key: LegendItem[]; reading: LegendItem[] } {
  if (!anySide) return { key: [...items], reading: [] }
  return {
    key: items.filter((i) => i.key !== 'meetings'),
    reading: items.filter((i) => i.key === 'meetings'),
  }
}

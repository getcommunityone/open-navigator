import { describe, expect, it } from 'vitest'
import { splitCountyKey } from './countyMapKey'
import type { LegendItem } from '../chart/ChartFrame'

const items: LegendItem[] = [
  { key: 'against', label: 'Against' },
  { key: 'for', label: 'For' },
  { key: 'neutral', label: 'Neutral' },
  { key: 'meetings', label: 'Came up at meetings, no side known (darker = more meetings)', shape: 'ramp', ramp: ['#eee', '#999'] },
  { key: 'empty', label: 'Not in the meetings we have recorded' },
]

describe('splitCountyKey (#1840, owner 2026-12-04)', () => {
  it('moves the grey meetings ramp into "How to read this map" when sides are drawn', () => {
    const { key, reading } = splitCountyKey(items, true)
    expect(key.map((i) => i.key)).toEqual(['against', 'for', 'neutral'])
    expect(reading.map((i) => i.key)).toEqual(['meetings', 'empty'])
    expect(reading[0]!.shape).toBe('ramp')
  })

  it('moves the national map\'s "didn\'t come up" row too, and keeps the no-recordings box (#2207)', () => {
    const national: LegendItem[] = [...items.slice(0, 4), { key: 'quiet', label: 'We record meetings here; this didn’t come up' }, { key: 'no-recordings', label: 'No recordings', shape: 'box' }]
    const { key, reading } = splitCountyKey(national, true)
    expect(key.map((i) => i.key)).toEqual(['against', 'for', 'neutral', 'no-recordings'])
    expect(reading.map((i) => i.key)).toEqual(['meetings', 'quiet'])
  })

  it('keeps the ramp in the key when it is the only colour scale on the map', () => {
    const { key, reading } = splitCountyKey(items.filter((i) => !['against', 'for', 'neutral'].includes(i.key)), false)
    expect(key.map((i) => i.key)).toEqual(['meetings', 'empty'])
    expect(reading).toEqual([])
  })
})

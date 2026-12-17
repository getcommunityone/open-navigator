import { describe, expect, it } from 'vitest'
import { datesFromUrl, presetOf, presetRange, rangeLabel, realDay } from './searchDates'

const url = (s: string) => datesFromUrl(new URLSearchParams(s))

describe('search dates (#4268)', () => {
  it('reads one end or both from the address', () => {
    expect(url('date_from=2026-06-01')).toEqual({ from: '2026-06-01', to: '' })
    expect(url('date_from=2026-06-01&date_to=2026-06-01')).toEqual({ from: '2026-06-01', to: '2026-06-01' })
    expect(url('q=zoning')).toBeNull()
  })

  it('counts a day that can’t be, or an end before its start, as none', () => {
    for (const bad of ['June', '2026-02-30', '2026-6-1', '0002-06-01', '']) expect(realDay(bad)).toBe('')
    expect(url('date_from=2026-06-02&date_to=2026-06-01')).toBeNull()
    expect(url('date_from=2026-02-30&date_to=2026-06-01')).toEqual({ from: '', to: '2026-06-01' })
  })

  it('works out the presets, across a year end too', () => {
    expect(presetRange('month', '2027-01-10')).toEqual({ from: '2026-12-11', to: '2027-01-10' })
    expect(presetRange('year', '2026-12-17')).toEqual({ from: '2026-01-01', to: '2026-12-31' })
  })

  it('knows which preset a range is, and calls an old one custom', () => {
    expect(presetOf(presetRange('month', '2026-12-17'), '2026-12-17')).toBe('month')
    expect(presetOf(presetRange('month', '2026-12-17'), '2026-12-20')).toBe('custom')
    expect(presetOf(null, '2026-12-17')).toBe('any')
  })

  it('names the days themselves', () => {
    expect(rangeLabel({ from: '2026-06-01', to: '2026-11-30' })).toBe('Jun 1, 2026 to Nov 30, 2026')
    expect(rangeLabel({ from: '2026-06-01', to: '' })).toBe('Since Jun 1, 2026')
    expect(rangeLabel({ from: '', to: '2026-11-30' })).toBe('Up to Nov 30, 2026')
  })
})

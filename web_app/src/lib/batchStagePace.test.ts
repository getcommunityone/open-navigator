import { describe, expect, it } from 'vitest'
import { fmtEta, stagePaceLabel } from './batchStagePace'

describe('stagePaceLabel (#3689)', () => {
  it('shows the rate and the estimated finish', () => {
    // 49 places an hour, 33,487 left: about 28.5 days
    expect(stagePaceLabel(1713, 35200, 3600 / 49)).toBe('49/hr · done in ~28.5d')
  })
  it('shows no pace before there is one', () => {
    expect(stagePaceLabel(0, 100, null)).toBeNull()
    expect(stagePaceLabel(0, 100, 0)).toBeNull()
  })
  it('shows only the rate when nothing is left', () => {
    expect(stagePaceLabel(100, 100, 60)).toBe('60/hr')
  })
  it('keeps one decimal for a slow stage', () => {
    expect(stagePaceLabel(0, 3, 3600 * 4)).toBe('0.3/hr · done in ~12h')
  })
})

describe('fmtEta', () => {
  it('formats minutes, hours and days', () => {
    expect(fmtEta(0.5)).toBe('30m')
    expect(fmtEta(5)).toBe('5h')
    expect(fmtEta(72)).toBe('3.0d')
    expect(fmtEta(0)).toBe('—')
  })
})

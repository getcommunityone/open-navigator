import { describe, expect, it } from 'vitest'
import { parseWindowInput, previewText } from './launchWindowLogic'

describe('parseWindowInput', () => {
  it('blank means no limit, bad values are null', () => {
    expect(parseWindowInput('', 365)).toBeUndefined()
    expect(parseWindowInput('14', 365)).toBe(14)
    expect(parseWindowInput('0', 365)).toBeNull()
    expect(parseWindowInput('366', 365)).toBeNull()
    expect(parseWindowInput('2.5', 365)).toBeNull()
  })
})

describe('previewText', () => {
  const base = { valid: true, loading: false, failed: false, n: 10 }
  const cap = { jurisdictions: 969, videos: 3150, by_state: [] }
  const ana = { jurisdictions: 5, videos: 9, by_state: [] }
  it('shows the API counts and the window', () => {
    const t = previewText({ ...base, captions: cap, analyze: ana, days: 14 })
    expect(t).toContain('3,150 videos in 969 places in the last 14 days (up to 10 per place)')
    expect(t).toContain('9 of them in 5 places already have captions')
  })
  it('says no date limit when days is blank', () => {
    expect(previewText({ ...base, captions: cap, analyze: ana })).toContain('with no date limit')
  })
  it('never invents numbers while loading, on error or on bad input', () => {
    expect(previewText({ ...base, loading: true })).toBe('Counting videos…')
    expect(previewText({ ...base, failed: true })).toBe('Count unavailable.')
    expect(previewText({ ...base, valid: false })).toContain('Enter a whole number')
  })
})

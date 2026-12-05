import { describe, expect, it } from 'vitest'
import { barShare } from './displayFit'

// #1770: each bar says its count and its share of the bars drawn, so nothing has to be matched to a key.
describe('barShare', () => {
  it('is the rounded percent of the drawn total', () => {
    expect(barShare(76, 172)).toBe('44%')
    expect(barShare(1, 2)).toBe('50%')
  })
  it('says "under 1%" for a share that rounds to 0, never "0%"', () => {
    expect(barShare(1, 300)).toBe('under 1%')
    expect(barShare(1, 172)).toBe('1%')
  })
  it('is empty with nothing drawn', () => {
    expect(barShare(0, 0)).toBe('')
  })
})

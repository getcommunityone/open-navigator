import { describe, expect, it } from 'vitest'
import { chartWidthOf, shouldSlide } from './chartSettle'

describe('chartWidthOf', () => {
  it('uses a real reading, rounded', () => {
    expect(chartWidthOf(318.4, 540, 540)).toBe(318)
    expect(chartWidthOf(578, 318, 540)).toBe(578)
  })
  it('keeps the last real width when the host reads 0 (hidden or not laid out)', () => {
    expect(chartWidthOf(0, 318, 540)).toBe(318)
  })
  it('gives the fallback only when nothing real was ever read', () => {
    expect(chartWidthOf(0, null, 540)).toBe(540)
    expect(chartWidthOf(null, null, 540)).toBe(540)
    expect(chartWidthOf(0, null, 0)).toBe(0)
  })
})

describe('shouldSlide', () => {
  it('slides for a change of grouping at the same width', () => {
    expect(shouldSlide({ prevGrouping: 'all', grouping: 'year', prevWidth: 318, width: 318 })).toBe(true)
  })
  it('does not slide for a change of width alone', () => {
    expect(shouldSlide({ prevGrouping: 'all', grouping: 'all', prevWidth: 318, width: 578 })).toBe(false)
  })
  it('does not slide when the width and the grouping change together', () => {
    expect(shouldSlide({ prevGrouping: 'all', grouping: 'year', prevWidth: 318, width: 578 })).toBe(false)
  })
  it('does not slide on the first draw', () => {
    expect(shouldSlide({ prevGrouping: null, grouping: 'all', prevWidth: null, width: 318 })).toBe(false)
  })
})

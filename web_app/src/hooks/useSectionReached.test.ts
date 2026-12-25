import { describe, expect, it } from 'vitest'
import { sectionReached } from './useSectionReached'

describe('sectionReached (#5277)', () => {
  it('underlines Search only once its section is in the upper part of the window', () => {
    expect(sectionReached(2000, 900)).toBe(false)
    expect(sectionReached(500, 900)).toBe(false)
    expect(sectionReached(60, 900)).toBe(true)
    expect(sectionReached(-800, 900)).toBe(true)
  })
})

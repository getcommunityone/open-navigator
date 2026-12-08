import { describe, expect, it } from 'vitest'
import { BOX_COLORS, RANK_INK } from './storyColors'

describe('map card rank mark (#2491)', () => {
  it('is neutral ink, never a side colour', () => {
    const sides = [BOX_COLORS.for, BOX_COLORS.against].map((c) => c.toLowerCase())
    expect(sides).not.toContain(RANK_INK.toLowerCase())
    expect(RANK_INK.toLowerCase()).not.toBe('#0f766e')
  })
})

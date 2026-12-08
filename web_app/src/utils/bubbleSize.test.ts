import { describe, expect, it } from 'vitest'
import { bubbleKeyCounts, countBubbleRadiusPx } from './censusMapTransforms'

describe('countBubbleRadiusPx (#2402)', () => {
  it('has no bubble without a count', () => {
    expect(countBubbleRadiusPx(0, 10)).toBe(0)
    expect(countBubbleRadiusPx(null, 10)).toBe(0)
    expect(countBubbleRadiusPx(undefined, 10)).toBe(0)
    expect(countBubbleRadiusPx(5, 0)).toBe(0)
  })
  it('gives the largest count the largest radius and any count at least the smallest', () => {
    expect(countBubbleRadiusPx(100, 100, 4, 20)).toBe(20)
    expect(countBubbleRadiusPx(1, 10000, 4, 20)).toBeGreaterThanOrEqual(4)
  })
  it('follows the square root: a quarter of the count is half the span', () => {
    expect(countBubbleRadiusPx(25, 100, 0, 20)).toBeCloseTo(10, 6)
    expect(countBubbleRadiusPx(50, 100)).toBeLessThan(countBubbleRadiusPx(100, 100))
  })
})

describe('bubbleKeyCounts (#2402)', () => {
  it('lists the real largest count first, then smaller steps without repeats', () => {
    expect(bubbleKeyCounts(40)).toEqual([40, 10, 1])
    expect(bubbleKeyCounts(2)).toEqual([2, 1])
    expect(bubbleKeyCounts(1)).toEqual([1])
    expect(bubbleKeyCounts(0)).toEqual([])
  })
})

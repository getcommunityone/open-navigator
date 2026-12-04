import { describe, expect, it } from 'vitest'
import { flexCut, largestZoomThatFits } from './fitZoom'

describe('largestZoomThatFits: the phone fit chooses its zoom in one step (#1731)', () => {
  it('leaves a block that fits as it is', () => {
    expect(largestZoomThatFits(() => true, 0.55)).toBe(1)
  })

  it('finds the largest zoom, in hundredths, at which the block fits', () => {
    expect(largestZoomThatFits((z) => z <= 0.667, 0.55)).toBe(0.66)
    expect(largestZoomThatFits((z) => z <= 0.9, 0.55)).toBe(0.9)
    expect(largestZoomThatFits((z) => z <= 0.55, 0.55)).toBe(0.55)
  })

  it('stops at the smallest zoom when the block is too tall even there', () => {
    expect(largestZoomThatFits(() => false, 0.55)).toBe(0.55)
  })

  it('tries only zooms between the smallest and 1, each a whole number of hundredths, and only a handful of them', () => {
    const tried: number[] = []
    largestZoomThatFits((z) => {
      tried.push(z)
      return z <= 0.71
    }, 0.55)
    expect(tried.every((z) => z >= 0.55 && z <= 1)).toBe(true)
    expect(tried.every((z) => Math.abs(z * 100 - Math.round(z * 100)) < 1e-9)).toBe(true)
    // Each try is a layout of the block in the browser: 46 candidates must not mean 46 layouts.
    expect(tried.length).toBeLessThanOrEqual(8)
  })

  it('gives the same answer every time it is asked the same question', () => {
    const fits = (z: number) => z * (120 + 9000 / (340 / z)) <= 334
    expect(largestZoomThatFits(fits, 0.55)).toBe(largestZoomThatFits(fits, 0.55))
  })
})

describe('flexCut: the part of a block that gives way before the block is zoomed (#1724)', () => {
  it('takes the whole overflow off the part when the part can spare it', () => {
    // A 240px map in a figure 60px too tall: the map goes to 180 and nothing is zoomed.
    expect(flexCut(60, 240, 120)).toBe(60)
  })

  it('stops at the part\'s smallest size and leaves the rest to the zoom', () => {
    expect(flexCut(200, 240, 120)).toBe(120)
  })

  it('takes nothing when the block fits, or the part is already at its smallest', () => {
    expect(flexCut(0, 240, 120)).toBe(0)
    expect(flexCut(-20, 240, 120)).toBe(0)
    expect(flexCut(60, 120, 120)).toBe(0)
    expect(flexCut(60, 90, 120)).toBe(0)
  })
})

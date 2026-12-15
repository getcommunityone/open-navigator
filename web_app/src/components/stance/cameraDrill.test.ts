import { describe, expect, it } from 'vitest'
import { INDIVIDUAL_ZOOM, countyBubbleTitle, fitOf, showCountyBubbles } from './cameraDrill'

// #3492: one click from a state's county view to the street. Test-only values: nothing here is served.
describe('camera drill (#3492)', () => {
  it('shows county bubbles on a state map at its opening zoom or wider, never on the national map', () => {
    expect(showCountyBubbles('MT', 6, 6)).toBe(true)
    expect(showCountyBubbles('MT', 5, 6)).toBe(true)
    expect(showCountyBubbles('MT', 7, 6)).toBe(false)
    expect(showCountyBubbles(null, 4, 4)).toBe(false)
    expect(showCountyBubbles('MT', 6, null)).toBe(false)
  })
  it("a click on a county fits that county's cameras, straight to at most street level", () => {
    expect(fitOf({ west: -114.2, south: 46.7, east: -113.8, north: 47.0 })).toEqual({
      bounds: [
        [46.7, -114.2],
        [47.0, -113.8],
      ],
      maxZoom: INDIVIDUAL_ZOOM,
    })
  })
  it('a bubble with no bounds (one camera, or merged on screen) has no fit', () => {
    expect(fitOf({ west: null, south: null, east: null, north: null })).toBeNull()
    expect(fitOf({})).toBeNull()
  })
  it("names the county, its count and what a click does", () => {
    expect(countyBubbleTitle('Missoula County', 1)).toBe('Missoula County: 1 camera · click to see them on the street')
    expect(countyBubbleTitle(null, 1200)).toBe('County not named: 1,200 cameras · click to see them on the street')
  })
})

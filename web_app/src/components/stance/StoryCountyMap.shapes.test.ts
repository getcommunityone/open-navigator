import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #2402: the home page's drilled state map is drawn like the Census county bubble map: plain county shapes, no dot grid.
const county = readFileSync(new URL('./StoryCountyMap.tsx', import.meta.url), 'utf8')

describe('the state map draws shapes and bubbles, not a dot grid (#2402)', () => {
  it('draws no boxes and no progressive dot drawing', () => {
    expect(county).not.toMatch(/<MapBox\b/)
    expect(county).not.toMatch(/useFlightProgressiveCount|useProgressiveCount/)
    expect(county).not.toMatch(/grid\.dots\.slice/)
  })
  it('draws each county as a path and the neighbouring states as outlines', () => {
    expect(county).toMatch(/data-counties=""/)
    expect(county).toMatch(/data-neighbours=""/)
    expect(county).toMatch(/grid\.feats\.map\(\(f\) =>[\s\S]*?<path/)
  })
  it('draws every town as the same dot, never sized by its meetings, with no size key (#2548)', () => {
    expect(county).toMatch(/TOWN_DOT_PX/)
    expect(county).not.toMatch(/countBubbleRadiusPx/)
    expect(county).not.toMatch(/Bubble size = meetings/)
    expect(county).not.toMatch(/data-bubble-counts/)
  })
})

const home = readFileSync(new URL('../home/HomeShapeMap.tsx', import.meta.url), 'utf8')

describe('the home drilled map draws towns as equal dots (#2548)', () => {
  it('never sizes a town by its meetings and has no size key', () => {
    expect(home).toMatch(/r: TOWN_DOT_PX/)
    expect(home).not.toMatch(/countBubbleRadiusPx/)
    expect(home).not.toMatch(/Bubble size = meetings/)
    expect(home).not.toMatch(/data-bubble-counts/)
  })
})

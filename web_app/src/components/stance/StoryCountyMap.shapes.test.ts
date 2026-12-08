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
  it('sizes a bubble from its real meetings with the shared square-root helper, and shows the size key only on the cities layer', () => {
    expect(county).toMatch(/countBubbleRadiusPx\(p\.meetings \|\| 0, ringMax\)/)
    expect(county).toMatch(/shown === 'cities' && ringMax > 0/)
  })
})

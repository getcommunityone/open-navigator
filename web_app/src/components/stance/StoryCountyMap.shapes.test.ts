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
  it('draws no town dots: counties shade by their meetings instead (#2916)', () => {
    expect(county).not.toMatch(/TOWN_DOT_PX|stance-map-place|BUBBLE_FILL/)
    expect(county).not.toMatch(/shown === 'cities'/)
    expect(county).toMatch(/meetingsShade\(n, max\)/)
  })
})

const home = readFileSync(new URL('../home/HomeShapeMap.tsx', import.meta.url), 'utf8')

describe('the home drilled map shades counties, never dots (#2916)', () => {
  it('has no town dots or cities note, and fills counties by meetings when no side is drawn', () => {
    expect(home).not.toMatch(/TOWN_DOT_PX|BUBBLE_FILL|data-towns|data-layer-note="cities"/)
    expect(home).toMatch(/meetingsShade\(countyMeetings\.get\(id\), maxCountyMeetings\)/)
    expect(home).toMatch(/meetingsKey\(/)
  })
})

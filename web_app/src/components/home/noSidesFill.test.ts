import { describe, expect, it } from 'vitest'
import { noSidesFill } from './StoryStatesMap'
import { MEETING_GREYS } from './StoryStatesMap'
import { BOX_COLORS } from './storyColors'

// #1818: a map with no reading of sides is grey by meeting count; teal means a side on every map.
describe('noSidesFill', () => {
  it('is a grey from the ramp, darker for more meetings', () => {
    const few = noSidesFill(1, 100)
    const many = noSidesFill(100, 100)
    expect(MEETING_GREYS as readonly string[]).toContain(few)
    expect(MEETING_GREYS as readonly string[]).toContain(many)
    expect(MEETING_GREYS.indexOf(many as never)).toBeGreaterThan(MEETING_GREYS.indexOf(few as never))
  })
  it('is never the "spoke for" teal', () => {
    for (const n of [1, 5, 50, 100]) expect(noSidesFill(n, 100)).not.toBe(BOX_COLORS.for)
  })
})

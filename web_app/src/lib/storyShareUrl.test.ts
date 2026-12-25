import { describe, expect, it } from 'vitest'
import { buildStoryShareUrl } from './storyShareUrl'

describe('buildStoryShareUrl', () => {
  it('keeps state, city and screen', () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/data-centers', '?state=AL&city=Tuscaloosa&screen=voices')).toBe(
      'https://x.org/stories/data-centers?state=AL&city=Tuscaloosa&screen=voices',
    )
  })
  it('keeps the county a reader drilled into on the map (#4269, #4392)', () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/data-centers/alabama', '?county=01125&utm_source=a')).toBe(
      'https://x.org/stories/data-centers/alabama?county=01125',
    )
  })
  it('drops utm_* and unknown parameters', () => {
    expect(
      buildStoryShareUrl('https://x.org', '/stories/data-centers', '?utm_source=a&state=TX&fbclid=1&foo=bar&utm_medium=b&screen=map'),
    ).toBe('https://x.org/stories/data-centers?state=TX&screen=map')
  })
  it('has no query when nothing is kept', () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/data-centers', '?utm_source=a')).toBe('https://x.org/stories/data-centers')
  })
  it("keeps a topic site page's map layer", () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/entertainment', '?section=places&layer=venues')).toBe(
      'https://x.org/stories/entertainment?section=places&layer=venues',
    )
  })
})

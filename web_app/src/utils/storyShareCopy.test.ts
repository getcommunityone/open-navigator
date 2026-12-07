import { describe, expect, it } from 'vitest'
import { buildStoryShareUrl } from '../lib/storyShareUrl'
import { composeShareCopy, screenShareParts, sharePlaceLabel } from './storyShareCopy'

describe('sharePlaceLabel', () => {
  it('matches the active scope', () => {
    expect(sharePlaceLabel(null)).toBe('National')
    expect(sharePlaceLabel('Alabama')).toBe('Alabama')
    expect(sharePlaceLabel('Alabama', 'Tuscaloosa')).toBe('Tuscaloosa, Alabama')
  })
})

describe('composeShareCopy', () => {
  it('uses the headline plus the site, and the facts as text', () => {
    const c = composeShareCopy({
      headline: 'Alabama is divided on data centers.',
      topic: 'data centers',
      placeLabel: 'Alabama',
      facts: ['A data center came up in 91 meetings in Alabama.', 'Most meetings were against data centers: 6 of 8 where the public spoke.'],
    })
    expect(c.title).toBe('Alabama is divided on data centers · CommunityOne Navigator')
    expect(c.text).toBe('A data center came up in 91 meetings in Alabama. Most meetings were against data centers: 6 of 8 where the public spoke.')
  })
  it('falls back to topic plus place without a headline', () => {
    expect(composeShareCopy({ headline: null, topic: 'data centers', placeLabel: 'National' }).title).toBe('Data centers in National · CommunityOne Navigator')
    expect(composeShareCopy({ headline: '  ', topic: 'data centers', placeLabel: 'Tuscaloosa, Alabama' }).title).toBe(
      'Data centers in Tuscaloosa, Alabama · CommunityOne Navigator',
    )
  })
  it('omits the text with no facts', () => {
    expect(composeShareCopy({ headline: 'x', topic: 't', placeLabel: 'p', facts: [null, '', '  '] }).text).toBeUndefined()
    expect('text' in composeShareCopy({ headline: 'x', topic: 't', placeLabel: 'p' })).toBe(false)
  })
  it('has no HTML in the text and at most two sentences', () => {
    const c = composeShareCopy({ topic: 't', placeLabel: 'p', facts: ['It came up in <mark>12</mark> meetings. Second one. Third one.'] })
    expect(c.text).toBe('It came up in 12 meetings. Second one.')
    expect(c.text).not.toMatch(/[<>]/)
  })
})

describe('per-screen share copy', () => {
  const base = {
    headline: 'Alabama is divided on data centers.',
    topic: 'data centers',
    placeLabel: 'Alabama',
    facts: ['A data center came up in 91 meetings in Alabama.'],
  }
  it('a non-Overview screen uses its own heading and facts line', () => {
    const own = screenShareParts({ overview: false, heading: 'Where data centers came up in Alabama.', context: '12 sites counted from the record.' })
    const c = composeShareCopy({ ...base, ...own })
    expect(c.title).toBe('Where data centers came up in Alabama · CommunityOne Navigator')
    expect(c.text).toBe('12 sites counted from the record.')
  })
  it('the Overview uses the caption title and basis', () => {
    const own = screenShareParts({ overview: true, heading: 'Where data centers came up in Alabama.', context: 'x.' })
    expect(own).toEqual({})
    const c = composeShareCopy({ ...base, ...own })
    expect(c.title).toBe('Alabama is divided on data centers · CommunityOne Navigator')
    expect(c.text).toBe('A data center came up in 91 meetings in Alabama.')
  })
  it('a screen with no usable heading falls back to the caption', () => {
    for (const heading of [undefined, '', 'Loading nonprofits…', 'The nonprofits could not be loaded right now.', 42]) {
      expect(screenShareParts({ overview: false, heading })).toEqual({})
    }
    const c = composeShareCopy({ ...base, ...screenShareParts({ overview: false, heading: '' }) })
    expect(c.title).toBe('Alabama is divided on data centers · CommunityOne Navigator')
  })
  it('a heading without a usable facts line keeps the caption basis; questions are not facts', () => {
    const own = screenShareParts({ overview: false, heading: 'Who spoke up.', context: 'What next?' })
    expect(own).toEqual({ screenHeading: 'Who spoke up.' })
    expect(composeShareCopy({ ...base, ...own }).text).toBe('A data center came up in 91 meetings in Alabama.')
  })
})

describe('share URL', () => {
  it('keeps state, city and screen and drops the rest', () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/data-centers', '?state=AL&city=Tuscaloosa&screen=overview&utm_source=a&foo=1')).toBe(
      'https://x.org/stories/data-centers?state=AL&city=Tuscaloosa&screen=overview',
    )
  })
})

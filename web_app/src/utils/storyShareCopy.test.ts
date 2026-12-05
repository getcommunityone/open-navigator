import { describe, expect, it } from 'vitest'
import { buildStoryShareUrl } from '../lib/storyShareUrl'
import { composeShareCopy, sharePlaceLabel } from './storyShareCopy'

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
    expect(c.title).toBe('Alabama is divided on data centers · Open Navigator')
    expect(c.text).toBe('A data center came up in 91 meetings in Alabama. Most meetings were against data centers: 6 of 8 where the public spoke.')
  })
  it('falls back to topic plus place without a headline', () => {
    expect(composeShareCopy({ headline: null, topic: 'data centers', placeLabel: 'National' }).title).toBe('Data centers in National · Open Navigator')
    expect(composeShareCopy({ headline: '  ', topic: 'data centers', placeLabel: 'Tuscaloosa, Alabama' }).title).toBe(
      'Data centers in Tuscaloosa, Alabama · Open Navigator',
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

describe('share URL', () => {
  it('keeps state, city and screen and drops the rest', () => {
    expect(buildStoryShareUrl('https://x.org', '/stories/data-centers', '?state=AL&city=Tuscaloosa&screen=overview&utm_source=a&foo=1')).toBe(
      'https://x.org/stories/data-centers?state=AL&city=Tuscaloosa&screen=overview',
    )
  })
})

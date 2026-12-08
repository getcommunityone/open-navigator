import { describe, expect, it } from 'vitest'
import { outcomeCardHref, rowIsLink } from './homeOutcomes'

const AL = { stateCode: 'AL', city: null }

describe('outcomeCardHref: each row opens the list it counts (#2594)', () => {
  it('data centers (the Data Center Story)', () => {
    expect(outcomeCardHref('data-centers', AL, 'meetings')).toBe('/stories/data-centers?state=AL&screen=meetings')
    expect(outcomeCardHref('data-centers', AL, 'votes')).toBe('/stories/data-centers?state=AL&screen=outcomes')
    expect(outcomeCardHref('data-centers', AL, 'upcoming')).toBe('/stories/data-centers?state=AL&screen=upcoming')
    // Its open state bills are listed on its Coming up screen.
    expect(outcomeCardHref('data-centers', AL, 'bills')).toBe('/stories/data-centers?state=AL&screen=upcoming')
    expect(outcomeCardHref('data-centers', AL, 'news')).toBe('/stories/data-centers?state=AL&screen=overview#news')
    // The Data Center Story has no ballot screen: no link rather than a generic page.
    expect(outcomeCardHref('data-centers', AL, 'ballot')).toBeNull()
  })

  it('a topic story', () => {
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'meetings')).toBe('/stories/homelessness-and-shelters?state=AL&screen=said')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'votes')).toBe('/stories/homelessness-and-shelters?state=AL&screen=outcomes')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'upcoming')).toBe('/stories/homelessness-and-shelters?state=AL&screen=upcoming')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'bills')).toBe('/stories/homelessness-and-shelters?state=AL&screen=bills')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'ballot')).toBe('/stories/homelessness-and-shelters?state=AL&screen=ballot')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'news')).toBe('/stories/homelessness-and-shelters?state=AL&screen=overview#news')
  })

  it('carries the city only with its state, and national has no place', () => {
    expect(outcomeCardHref('data-centers', { stateCode: 'AL', city: 'Tuscaloosa' }, 'meetings')).toBe('/stories/data-centers?state=AL&city=Tuscaloosa&screen=meetings')
    expect(outcomeCardHref('data-centers', { stateCode: null, city: 'Tuscaloosa' }, 'meetings')).toBe('/stories/data-centers?screen=meetings')
  })
})

describe('rowIsLink: a row whose count is 0 or "—" is not a link (#2594)', () => {
  it('links only a real count above zero', () => {
    expect(rowIsLink({ value: 3 })).toBe(true)
    expect(rowIsLink({ value: 0 })).toBe(false)
    expect(rowIsLink({ value: null })).toBe(false)
  })
})

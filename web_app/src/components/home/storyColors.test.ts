import { describe, expect, it } from 'vitest'
import {
  BOX_COLORS,
  OFFICIAL_COLORS,
  PUBLIC_AGAINST_COLOR,
  hasDisagreement,
  hasOfficialAction,
  leanFill,
  leanLine,
  officialBands,
  tint,
} from './storyColors'

describe('tint', () => {
  it('mixes toward white', () => {
    expect(tint('#000000', 0.5)).toBe('#808080')
    expect(tint('#B4443F', 0)).toBe('#B4443F')
    expect(tint('#B4443F', 1)).toBe('#FFFFFF')
  })
  it('leaves a non-hex colour alone', () => {
    expect(tint('red', 0.5)).toBe('red')
  })
})

describe('public-against colour', () => {
  it('is a lighter tint, distinct from Spoke against and the meeting grey', () => {
    expect(PUBLIC_AGAINST_COLOR).not.toBe(BOX_COLORS.against)
    expect(PUBLIC_AGAINST_COLOR).not.toBe(BOX_COLORS.meetings)
  })
})

describe('leanLine', () => {
  it('is null when nothing is on record', () => {
    expect(leanLine(undefined)).toBeNull()
    expect(leanLine({ public_against_meetings: 0, disagreement_meetings: 0 })).toBeNull()
  })
  it('names each count only when above 0', () => {
    expect(leanLine({ public_against_meetings: 3, disagreement_meetings: 0 })).toBe(
      'The public mostly opposed in 3 meetings.',
    )
    expect(leanLine({ public_against_meetings: 1, disagreement_meetings: 1 })).toBe(
      'The public mostly opposed in 1 meeting; officials sided against the public in 1 meeting.',
    )
    expect(leanLine({ public_against_meetings: 0, disagreement_meetings: 2 })).toBe(
      'Officials sided against the public in 2 meetings.',
    )
  })
})

describe('leanFill / hasDisagreement', () => {
  it('tints only with a public-against meeting', () => {
    expect(leanFill({ public_against_meetings: 2 }, '#ccc')).toBe(PUBLIC_AGAINST_COLOR)
    expect(leanFill({ public_against_meetings: 0, disagreement_meetings: 1 }, '#ccc')).toBe('#ccc')
    expect(leanFill(null, '#ccc')).toBe('#ccc')
  })
  it('outlines only with a disagreement meeting', () => {
    expect(hasDisagreement({ disagreement_meetings: 1 })).toBe(true)
    expect(hasDisagreement({ disagreement_meetings: 0 })).toBe(false)
    expect(hasDisagreement(undefined)).toBe(false)
  })
})

describe("officials' action (#1136)", () => {
  it('bands an area by real meetings: against or paused, then approved, then grey', () => {
    const bands = officialBands({ official_action_against_meetings: 2, official_action_for_meetings: 1 }, 10, 10)
    expect(bands).toEqual(['official_against', 'official_against', 'official_for', null, null, null, null, null, null, null])
    expect(officialBands({}, 10, 4)).toEqual([null, null, null, null])
    expect(officialBands({ official_action_for_meetings: 5 }, 3, 2)).toEqual(['official_for', 'official_for'])
  })
  it('uses tints lighter than the counted-speaker colours and names the action in the hover line', () => {
    expect(OFFICIAL_COLORS.official_for).not.toBe(BOX_COLORS.for)
    expect(OFFICIAL_COLORS.official_against).not.toBe(PUBLIC_AGAINST_COLOR)
    expect(hasOfficialAction({ official_action_against_meetings: 1 })).toBe(true)
    expect(hasOfficialAction({})).toBe(false)
    expect(leanLine({ official_action_for_meetings: 1, official_action_against_meetings: 2 })).toBe(
      "Where the public didn't comment, officials approved a project in 1 meeting; officials denied, paused or tabled it in 2 meetings.",
    )
  })
})

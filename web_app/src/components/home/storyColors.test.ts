import { describe, expect, it } from 'vitest'
import {
  BOX_COLORS,
  OFFICIAL_COLORS,
  PUBLIC_AGAINST_COLOR,
  byStateHasOfficialActionFields,
  hasDisagreement,
  hasOfficialAction,
  leanFill,
  leanLine,
  officialBands,
  resolveStateOfficialAction,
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
  it('is the full Spoke against red, never a pink tint, and not the meeting grey (#2275)', () => {
    expect(PUBLIC_AGAINST_COLOR).toBe(BOX_COLORS.against)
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
      'The public mostly opposed in 1 meeting; officials were for and most public speakers against in 1 meeting.',
    )
    expect(leanLine({ public_against_meetings: 0, disagreement_meetings: 2 })).toBe(
      'Officials were for and most public speakers against in 2 meetings.',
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
  it('uses the full side colours (#2275) and names the action in the hover line', () => {
    expect(OFFICIAL_COLORS.official_for).toBe(BOX_COLORS.for)
    expect(OFFICIAL_COLORS.official_against).toBe(BOX_COLORS.against)
    expect(hasOfficialAction({ official_action_against_meetings: 1 })).toBe(true)
    expect(hasOfficialAction({})).toBe(false)
    expect(leanLine({ official_action_for_meetings: 1, official_action_against_meetings: 2 })).toBe(
      "Where the public didn't comment, officials approved a project in 1 meeting; officials denied, paused or tabled it in 2 meetings.",
    )
  })
})

describe('resolveStateOfficialAction (#1603)', () => {
  it('prefers filtered byState counts over unfiltered stance counts, including 0 and absent states', () => {
    const byState = [
      { state_code: 'AL', meetings: 4, official_action_for_meetings: 1, official_action_against_meetings: 0 },
      { state_code: 'GA', meetings: 2, official_action_for_meetings: 0, official_action_against_meetings: 0 },
    ]
    expect(byStateHasOfficialActionFields(byState)).toBe(true)

    const alStance = { state_code: 'AL', official_action_for_meetings: 9, official_action_against_meetings: 7 }
    expect(resolveStateOfficialAction(byState[0], alStance, true)).toEqual({
      state_code: 'AL',
      official_action_for_meetings: 1,
      official_action_against_meetings: 0,
    })

    // Filtered out of byState completely -> official-action counts zero out instead of leaking national totals.
    const txStance = { state_code: 'TX', official_action_for_meetings: 3, official_action_against_meetings: 2 }
    expect(resolveStateOfficialAction(undefined, txStance, true)).toEqual({
      state_code: 'TX',
      official_action_for_meetings: 0,
      official_action_against_meetings: 0,
    })

    // State only in byState (no stance row) carries its filtered counts via makeEmpty (no unsafe cast).
    const empty = () => ({
      state_code: 'AL',
      meetings: 0,
      speakers_for: 0,
      speakers_against: 0,
      speakers_question: 0,
      speakers_neutral: 0,
      official_action_for_meetings: 0,
      official_action_against_meetings: 0,
    })
    expect(resolveStateOfficialAction(byState[0], undefined, true, empty)).toEqual({
      state_code: 'AL',
      meetings: 0,
      speakers_for: 0,
      speakers_against: 0,
      speakers_question: 0,
      speakers_neutral: 0,
      official_action_for_meetings: 1,
      official_action_against_meetings: 0,
    })
    expect(resolveStateOfficialAction(byState[1], undefined, true, empty)).toBeUndefined()

    // Empty filtered byState ([]) also counts as providing filtered official-action counts (0 everywhere).
    expect(byStateHasOfficialActionFields([])).toBe(true)
  })

  it('falls back to stance counts when a non-empty byState does not provide official-action fields', () => {
    expect(byStateHasOfficialActionFields([{ state_code: 'AL', meetings: 4 } as never])).toBe(false)
    expect(byStateHasOfficialActionFields(null)).toBe(false)
    const stance = { state_code: 'AL', official_action_for_meetings: 2, official_action_against_meetings: 1 }
    expect(resolveStateOfficialAction(undefined, stance, false)).toBe(stance)
  })
})

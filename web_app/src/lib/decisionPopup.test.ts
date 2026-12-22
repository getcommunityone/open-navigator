import { describe, expect, it } from 'vitest'
import { DECISION_POPUP_OPTIONS, decisionMeetingsHref } from './decisionPopup'

describe('decisionMeetingsHref', () => {
  it('links a 7-digit place geoid to its meetings page', () => {
    expect(decisionMeetingsHref('0177256')).toBe('/jurisdiction/0177256/meetings')
  })

  it('links a 5-digit county geoid to its meetings page', () => {
    expect(decisionMeetingsHref('01125')).toBe('/jurisdiction/01125/meetings')
  })

  it('trims surrounding whitespace before checking the geoid', () => {
    expect(decisionMeetingsHref(' 0177256 ')).toBe('/jurisdiction/0177256/meetings')
  })

  it('returns null when geoid is missing, blank, or not a 5/7-digit Census geoid', () => {
    expect(decisionMeetingsHref(null)).toBeNull()
    expect(decisionMeetingsHref(undefined)).toBeNull()
    expect(decisionMeetingsHref('')).toBeNull()
    expect(decisionMeetingsHref('   ')).toBeNull()
    expect(decisionMeetingsHref('tuscaloosa_0177256')).toBeNull()
    expect(decisionMeetingsHref('1234')).toBeNull()
    expect(decisionMeetingsHref('123456')).toBeNull()
    expect(decisionMeetingsHref('12345678')).toBeNull()
  })
})

describe('DECISION_POPUP_OPTIONS', () => {
  it('reuses the shared auto-pan padding', () => {
    expect(DECISION_POPUP_OPTIONS.autoPan).toBe(true)
    expect(DECISION_POPUP_OPTIONS.keepInView).toBe(true)
    expect(DECISION_POPUP_OPTIONS.autoPanPaddingTopLeft).toEqual([40, 90])
    expect(DECISION_POPUP_OPTIONS.autoPanPaddingBottomRight).toEqual([40, 40])
  })
})

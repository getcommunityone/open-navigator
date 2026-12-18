import { describe, expect, it } from 'vitest'
import { isDecidedOutcome, viewKicker, viewPrevailed, viewsEyebrow } from './decisionViews'

describe('isDecidedOutcome (#4421)', () => {
  it.each(['approved', 'Adopted', 'denied', 'passed', 'approved with conditions', 'recommended for approval', 'granted'])(
    '%s is decided',
    (o) => expect(isDecidedOutcome(o)).toBe(true),
  )
  it.each(['discussion', 'tabled', 'deferred', 'continued', 'postponed', 'public comment received', 'information received', null])(
    '%s is not decided',
    (o) => expect(isDecidedOutcome(o)).toBe(false),
  )
})

describe('viewPrevailed (#4421)', () => {
  it('holds for a decided, voted outcome whose view argued for it', () => {
    expect(viewPrevailed('denied', 0, 7, 'Deny the rezoning request.')).toBe(true)
    expect(viewPrevailed('approved', 5, 0, 'Approve the contract.')).toBe(true)
    expect(viewPrevailed('approved', 5, 2, 'Keep the park open on weekends.')).toBe(true)
  })
  it('fails when the view argued the opposite of what happened', () => {
    // The sampled liquor license: denied 4-5, leading view "Approve the variance".
    expect(viewPrevailed('denied', 4, 5, 'Approve the variance to add the SDDD license.')).toBe(false)
    expect(viewPrevailed('approved', 4, 3, 'Deny the permit.')).toBe(false)
  })
  it('fails with no recorded vote, or when nothing was decided', () => {
    expect(viewPrevailed('denied', 0, 0, 'Deny the claim.')).toBe(false)
    expect(viewPrevailed('discussion', 3, 1, 'Approve it.')).toBe(false)
    expect(viewPrevailed('tabled', 3, 2, 'Table it.')).toBe(false)
  })
})

describe('view labels (#4421)', () => {
  it('names the prevailing view only when it prevailed', () => {
    expect(viewKicker({ first: true, solo: false, prevailed: true })).toBe('The prevailing view')
    expect(viewKicker({ first: false, solo: false, prevailed: true })).toBe('Other view raised')
    expect(viewKicker({ first: true, solo: false, prevailed: false })).toBe('One view')
    expect(viewKicker({ first: false, solo: false, prevailed: false })).toBe('Another view')
  })
  it('keeps Unanimous and the deferral label', () => {
    expect(viewKicker({ first: true, solo: true, prevailed: true, unanimous: true })).toBe('Unanimous')
    expect(viewKicker({ first: true, solo: false, prevailed: false, deferred: true })).toBe('Why it was deferred')
    expect(viewKicker({ first: true, solo: true, prevailed: false })).toBe('The view raised')
  })
  it('never says "The other side"', () => {
    for (const first of [true, false])
      for (const solo of [true, false])
        for (const prevailed of [true, false])
          expect(viewKicker({ first, solo, prevailed })).not.toMatch(/other side/i)
  })
  it('gives the block its eyebrow', () => {
    expect(viewsEyebrow({ single: false, prevailed: true })).toBe('Where they disagreed')
    expect(viewsEyebrow({ single: true, prevailed: false })).toBe('The view raised')
    expect(viewsEyebrow({ single: true, prevailed: true, unanimous: true })).toBe('Unanimous')
  })
})

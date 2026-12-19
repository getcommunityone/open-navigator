import { describe, expect, it } from 'vitest'
import { isDisputedMetadata } from '../utils/disputed'

describe('isDisputedMetadata (#4790)', () => {
  it('returns false for unanimous votes (0 against)', () => {
    expect(isDisputedMetadata({ votes_yes: 7, votes_no: 0 })).toBe(false)
    expect(isDisputedMetadata({ votes_yes: '7', votes_no: '0' })).toBe(false)
    expect(isDisputedMetadata({ votes_yes: 7, votes_no: 0, competing_views_count: 3 })).toBe(false)
    expect(isDisputedMetadata({ votes_yes: 0, votes_no: 5 })).toBe(false)
  })

  it('returns true for split votes', () => {
    expect(isDisputedMetadata({ votes_yes: 4, votes_no: 3 })).toBe(true)
    expect(isDisputedMetadata({ votes_yes: '5', votes_no: '2' })).toBe(true)
  })

  it('returns false when there are no votes and fewer than 2 competing views', () => {
    expect(isDisputedMetadata(undefined)).toBe(false)
    expect(isDisputedMetadata(null)).toBe(false)
    expect(isDisputedMetadata({})).toBe(false)
    expect(isDisputedMetadata({ votes_yes: 0, votes_no: 0 })).toBe(false)
    expect(isDisputedMetadata({ votes_yes: 0, votes_no: 0, competing_views_count: 1 })).toBe(false)
    expect(isDisputedMetadata({ votes_yes: 'null', votes_no: 'null', competing_views_count: 1 })).toBe(false)
  })

  it('returns true when there is no vote on record and at least 2 competing views', () => {
    expect(isDisputedMetadata({ competing_views_count: 2 })).toBe(true)
    expect(isDisputedMetadata({ votes_yes: 0, votes_no: 0, competing_views_count: 2 })).toBe(true)
  })
})

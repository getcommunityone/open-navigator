import { describe, expect, it } from 'vitest'
import { CARD_HOLD_MS, cardHoldDelay } from './mapCardHold'

const base = { inSlot: true, cardShown: true, nextHasCard: false, same: false }

describe('cardHoldDelay (#1715)', () => {
  it('holds the card while crossing a county that has none', () => {
    expect(cardHoldDelay(base)).toBe(CARD_HOLD_MS)
  })
  it('moves at once when the next county has its own card', () => {
    expect(cardHoldDelay({ ...base, nextHasCard: true })).toBe(0)
  })
  it('moves at once when no card is shown, or the card is not in the slot', () => {
    expect(cardHoldDelay({ ...base, cardShown: false })).toBe(0)
    expect(cardHoldDelay({ ...base, inSlot: false })).toBe(0)
  })
  it('does nothing for the county already shown', () => {
    expect(cardHoldDelay({ ...base, same: true })).toBe(0)
  })
})

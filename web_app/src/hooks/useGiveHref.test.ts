import { afterEach, describe, expect, it, vi } from 'vitest'
import { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from '../components/actions/DollarAsk'
import { ASK_STATES } from '../utils/givingStates'

const saved = vi.hoisted(() => ({ state: null as string | null }))
vi.mock('../contexts/LocationContext', () => ({ useSavedState: () => saved.state }))

import { useGiveHref } from './useGiveHref'

afterEach(() => { saved.state = null })

describe('where Donate goes (#5564, #5572)', () => {
  it('to our own form in every state we may ask in', () => {
    for (const state of ASK_STATES) {
      saved.state = state
      expect(useGiveHref()).toBe(ZEFFY_FORM_URL)
    }
  })
  it('to PayPal Giving Fund in any other state, never to our own form', () => {
    for (const state of ['GA', 'CA', 'NY', 'FL']) {
      saved.state = state
      expect(useGiveHref()).toBe(PAYPAL_DONATE_URL)
    }
  })
  it('to PayPal Giving Fund when no town is known', () => {
    expect(useGiveHref()).toBe(PAYPAL_DONATE_URL)
    saved.state = ''
    expect(useGiveHref()).toBe(PAYPAL_DONATE_URL)
  })
})

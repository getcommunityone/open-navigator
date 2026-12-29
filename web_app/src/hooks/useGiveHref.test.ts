import { afterEach, describe, expect, it, vi } from 'vitest'
import { ZEFFY_FORM_URL } from '../components/actions/DollarAsk'
import { ASK_STATES } from '../utils/givingStates'

const saved = vi.hoisted(() => ({ state: null as string | null }))
vi.mock('../contexts/LocationContext', () => ({ useSavedState: () => saved.state }))

import { useGiveHref } from './useGiveHref'

afterEach(() => { saved.state = null })

describe('where Donate shows (#5564)', () => {
  it('in every state we may ask in, and it is our own form', () => {
    for (const state of ASK_STATES) {
      saved.state = state
      expect(useGiveHref()).toBe(ZEFFY_FORM_URL)
    }
  })
  it('nowhere in a state that is not on the list', () => {
    for (const state of ['GA', 'CA', 'NY', 'FL']) {
      saved.state = state
      expect(useGiveHref()).toBeNull()
    }
  })
  it('nowhere when no town is known', () => {
    expect(useGiveHref()).toBeNull()
    saved.state = ''
    expect(useGiveHref()).toBeNull()
  })
})

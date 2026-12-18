import { describe, expect, it } from 'vitest'
import { ASK_STATES, mayAsk } from './givingStates'

describe('where we may ask for a gift (#4339)', () => {
  it('asks on an Alabama page, with no saved town or one in Alabama', () => {
    expect(mayAsk('AL', null)).toBe(true)
    expect(mayAsk('al', 'AL')).toBe(true)
  })

  it('never asks on another state, on a page with no state, or a reader from another state', () => {
    for (const s of ['GA', 'CA', '', null, undefined]) expect(mayAsk(s, null)).toBe(false)
    expect(mayAsk('GA', 'AL')).toBe(false)
    expect(mayAsk('AL', 'GA')).toBe(false)
  })

  it('lists exactly the states with a source on the nonprofit law page', () => {
    expect([...ASK_STATES]).toEqual(['AL', 'IA', 'ID', 'MO', 'NE', 'SD', 'TX'])
  })

  it('lists only 2-letter codes', () => {
    for (const s of ASK_STATES) expect(s).toMatch(/^[A-Z]{2}$/)
  })
})

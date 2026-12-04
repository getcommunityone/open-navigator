import { describe, expect, it } from 'vitest'
import { officialsMeetingsFor } from './officialsCount'

const states = [
  { state_code: 'GA', disagreement_meetings: 11 },
  { state_code: 'TX', disagreement_meetings: 9 },
  { state_code: 'OR', disagreement_meetings: 2 },
  { state_code: 'AL', disagreement_meetings: null },
]

describe('officialsMeetingsFor: the map states one count of meetings where officials sided against the public (#1760)', () => {
  it('states the nation\'s own count when the card has it, not the sum of the states drawn', () => {
    // 22 across the states on the map, 23 in the nation: one meeting has no state. The card's paragraph says 23.
    expect(officialsMeetingsFor({ stance: states, zoomedState: null, nationalTotal: 23 })).toBe(23)
  })

  it('falls back to the sum of the states when the nation\'s count is not given', () => {
    expect(officialsMeetingsFor({ stance: states, zoomedState: null, nationalTotal: null })).toBe(22)
    expect(officialsMeetingsFor({ stance: states, zoomedState: null })).toBe(22)
  })

  it('states the state\'s own count when the map is on one state, never the nation\'s', () => {
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'TX', nationalTotal: 23 })).toBe(9)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'AL', nationalTotal: 23 })).toBe(0)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'WY', nationalTotal: 23 })).toBe(0)
  })

  it('has nothing to state with no rows and no count', () => {
    expect(officialsMeetingsFor({ stance: null, zoomedState: null })).toBe(0)
  })
})

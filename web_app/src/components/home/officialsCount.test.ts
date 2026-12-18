import { describe, expect, it } from 'vitest'
import { officialsMeetingsFor } from './officialsCount'

const states = [
  { state_code: 'GA', disagreement_meetings: 11 },
  { state_code: 'TX', disagreement_meetings: 9 },
  { state_code: 'OR', disagreement_meetings: 2 },
  { state_code: 'AL', disagreement_meetings: null },
]

describe('officialsMeetingsFor: the map states one count of meetings where officials were for it and most public speakers against (#1760, #4566)', () => {
  it('states the count the page gives for its scope, not the sum of the states drawn', () => {
    // 22 across the states on the map, 23 in the nation: one meeting has no state. The card's paragraph says 23.
    expect(officialsMeetingsFor({ stance: states, zoomedState: null, scopeTotal: 23 })).toBe(23)
  })

  it('on a state, states the count the page gives for that state: the one its paragraph prints', () => {
    // The page's facts for Texas say 10 where the map's own row says 9: the title follows the paragraph.
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'TX', scopeTotal: 10 })).toBe(10)
  })

  it('states nothing while the page\'s count is not loaded, never the rows\' figure for a moment', () => {
    expect(officialsMeetingsFor({ stance: states, zoomedState: null, scopeTotal: null })).toBe(0)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'TX', scopeTotal: null })).toBe(0)
  })

  it('a page that gives no count uses the rows: the sum for the nation, the state\'s own row for a state', () => {
    expect(officialsMeetingsFor({ stance: states, zoomedState: null })).toBe(22)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'TX' })).toBe(9)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'AL' })).toBe(0)
    expect(officialsMeetingsFor({ stance: states, zoomedState: 'WY' })).toBe(0)
  })

  it('never states a negative count', () => {
    expect(officialsMeetingsFor({ stance: states, zoomedState: null, scopeTotal: -3 })).toBe(0)
  })

  it('has nothing to state with no rows and no count', () => {
    expect(officialsMeetingsFor({ stance: null, zoomedState: null })).toBe(0)
  })
})

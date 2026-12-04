import { describe, expect, it } from 'vitest'
import { coverageText } from './coverageLine'
import type { RecordedCoverageResponse } from '../api/sitesTimeline'

const cov = (governments: number | null, meetings: number | null, states: number | null = 1, available = true) =>
  ({ scope: { level: 'state' }, available, governments, meetings, states }) as RecordedCoverageResponse

describe('coverageText (#1348)', () => {
  it('states the real counts for a state, with the caveat, and a short phone form', () => {
    expect(coverageText(cov(29, 1035), { stateCode: 'FL', stateName: 'Florida', city: null })).toEqual({
      full: "From recordings of 29 Florida local governments (1,035 meetings). Many Florida governments aren't in our recordings yet.",
      short: "From 29 FL governments' recordings (1,035 meetings); many aren't in yet.",
    })
  })

  it('names the states nationally', () => {
    expect(coverageText(cov(2061, 137661, 45), { stateName: null, city: null })!.full).toBe(
      "From recordings of 2,061 local governments in 45 states (137,661 meetings). Many governments aren't in our recordings yet.",
    )
  })

  it('says "50 states and DC" when DC is one of the counted codes (#1705)', () => {
    const c = { ...cov(2061, 137661, 51), includes_dc: true } as RecordedCoverageResponse
    expect(coverageText(c, { stateName: null, city: null })!.full).toBe(
      "From recordings of 2,061 local governments in 50 states and DC (137,661 meetings). Many governments aren't in our recordings yet.",
    )
    const no = { ...cov(2061, 137661, 45), includes_dc: false } as RecordedCoverageResponse
    expect(coverageText(no, { stateName: null, city: null })!.full).toContain('in 45 states (')
    // One state beside the District reads "1 state and DC", not "1 states".
    const two = { ...cov(12, 300, 2), includes_dc: true } as RecordedCoverageResponse
    expect(coverageText(two, { stateName: null, city: null })!.full).toContain('in 1 state and DC (')
  })

  it('a city counts the governments named for it, singular when one', () => {
    expect(coverageText(cov(1, 1), { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' })).toEqual({
      full: 'From recordings of 1 Tuscaloosa local government (1 meeting).',
      short: 'Recorded: 1 meeting.',
    })
  })

  it('says so when no government is recorded, never a zero count', () => {
    expect(coverageText(cov(0, 0), { stateCode: 'WY', stateName: 'Wyoming', city: null })!.full).toBe(
      'No Wyoming local government is in our meeting recordings yet.',
    )
  })

  it('is null when the counts are unavailable', () => {
    expect(coverageText(cov(null, null, null, false), { stateCode: 'FL', stateName: 'Florida', city: null })).toBeNull()
    expect(coverageText(undefined, { stateName: null, city: null })).toBeNull()
  })
})

// #2175: the topic story's scope label uses the API's canonical scope.city once the response arrives.
import { describe, expect, it } from 'vitest'
import { canonicalScopeCity, storyScopeLabel } from './dataStory'
import type { TimelineScope } from '../api/topicTimeline'

const res = (scope: Partial<TimelineScope>) => ({
  scope: { level: 'city', state_code: 'AL', state: 'Alabama', city: null, ...scope } as TimelineScope,
})

describe('canonicalScopeCity (#2175)', () => {
  it('shows the URL value until the response arrives (no invented name)', () => {
    expect(canonicalScopeCity('tuscaloosa', 'AL', undefined)).toBe('tuscaloosa')
    expect(canonicalScopeCity('tuscaloosa', 'AL', null)).toBe('tuscaloosa')
  })

  it("uses the response's canonical scope.city once it arrives", () => {
    expect(canonicalScopeCity('tuscaloosa', 'AL', res({ city: 'Tuscaloosa' }))).toBe('Tuscaloosa')
  })

  it('stays as typed when the API echoes an unknown city', () => {
    expect(canonicalScopeCity('Nowhereville', 'AL', res({ city: 'Nowhereville' }))).toBe('Nowhereville')
  })

  it("ignores a response for another state or level, or with no city", () => {
    expect(canonicalScopeCity('tuscaloosa', 'AL', res({ state_code: 'GA', city: 'Tuscaloosa' }))).toBe('tuscaloosa')
    expect(canonicalScopeCity('tuscaloosa', 'AL', res({ level: 'state', city: null }))).toBe('tuscaloosa')
    expect(canonicalScopeCity('tuscaloosa', 'AL', res({ city: '  ' }))).toBe('tuscaloosa')
  })

  it('is null without a city or a state', () => {
    expect(canonicalScopeCity(null, 'AL', res({ city: 'Tuscaloosa' }))).toBeNull()
    expect(canonicalScopeCity('tuscaloosa', null, res({ city: 'Tuscaloosa' }))).toBeNull()
  })
})

describe('storyScopeLabel with a canonical city label (#2175)', () => {
  it('names the canonical city and keeps the queried city as asked', () => {
    const scope = { stateCode: 'AL', stateName: 'Alabama', city: 'tuscaloosa', cityLabel: 'Tuscaloosa' }
    expect(storyScopeLabel(scope)).toBe('Tuscaloosa, Alabama')
    expect(scope.city).toBe('tuscaloosa')
  })

  it('falls back to the city when no label is set', () => {
    expect(storyScopeLabel({ stateCode: 'AL', stateName: 'Alabama', city: 'tuscaloosa' })).toBe('tuscaloosa, Alabama')
    expect(storyScopeLabel({ stateCode: 'AL', stateName: 'Alabama', city: 'tuscaloosa', cityLabel: null })).toBe('tuscaloosa, Alabama')
  })
})

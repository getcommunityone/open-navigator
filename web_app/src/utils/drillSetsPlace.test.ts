import { describe, expect, it } from 'vitest'
import { carriedPlace, headerPlaceLabel, headerPlaceState, homeDrilledPlace, phonePlaceState, searchForScope } from './headerPlace'

// #2719: drilling a home topic map into a state makes it the page's place. `map_state` stays the one place in the URL.
const sp = (s: string) => new URLSearchParams(s)
const az = { state: 'AZ', city: 'Phoenix' }
const label = (s: ReturnType<typeof headerPlaceState>) => (s.kind === 'town' || s.kind === 'scoped' ? headerPlaceLabel(s.place) : s.kind)

describe('a drilled state is the home page place (#2719)', () => {
  it('the header names the drilled state, not the saved place or National', () => {
    expect(label(headerPlaceState('/', sp('map_state=AL'), az))).toBe('AL')
    expect(label(headerPlaceState('/', sp('scope=national&map_state=AL'), az))).toBe('AL')
    expect(label(headerPlaceState('/', sp('map_state=AL'), null))).toBe('AL')
  })
  it('back (no drill) restores the earlier scope: the saved place, or National', () => {
    expect(label(headerPlaceState('/', sp(''), az))).toBe('Phoenix, AZ')
    expect(headerPlaceState('/', sp('scope=national'), az).kind).toBe('national-saved')
    expect(headerPlaceState('/', sp('scope=national'), null).kind).toBe('national')
  })
  it('drilling into another state drops the city; into the page\'s own state keeps it', () => {
    expect(homeDrilledPlace(sp('state=GA&city=Atlanta&map_state=AL'), az)).toEqual({ stateCode: 'AL', city: null })
    expect(homeDrilledPlace(sp('state=GA&city=Atlanta&map_state=GA'), az)).toEqual({ stateCode: 'GA', city: 'Atlanta' })
    expect(homeDrilledPlace(sp('map_state=AZ'), az)).toEqual({ stateCode: 'AZ', city: 'Phoenix' })
    expect(homeDrilledPlace(sp('map_state=AL'), az)).toEqual({ stateCode: 'AL', city: null })
  })
  it('no drill, or a bad code, is no override', () => {
    expect(homeDrilledPlace(sp('state=GA'), az)).toBeNull()
    expect(homeDrilledPlace(sp('map_state=ZZ'), az)).toBeNull()
  })
  it('only home: a story keeps its own scope while its map shows another state', () => {
    expect(headerPlaceState('/stories/data-centers', sp('state=GA&map_state=AL'), az)).toEqual({ kind: 'scoped', place: { stateCode: 'GA', city: null } })
  })
  it('the links and searches the header carries name the drilled state', () => {
    expect(carriedPlace('/', sp('map_state=AL'))).toEqual({ state: 'AL', city: null })
    expect(carriedPlace('/', sp('state=GA&city=Atlanta&map_state=AL'))).toEqual({ state: 'AL', city: null })
    expect(carriedPlace('/', sp('state=GA&city=Atlanta'))).toEqual({ state: 'GA', city: 'Atlanta' })
    expect(carriedPlace('/', sp(''))).toBeNull()
    expect(carriedPlace('/stories/x', sp('state=GA&map_state=AL'))).toEqual({ state: 'GA', city: null })
  })
  it('the phone toggle shows the drilled state with National not selected', () => {
    expect(phonePlaceState('/', sp('map_state=AL'), az)).toEqual({ mode: 'toggle', place: 'AL', active: 'place', canToggle: true })
    expect(phonePlaceState('/', sp('scope=national&map_state=AL'), az)).toEqual({ mode: 'toggle', place: 'AL', active: 'place', canToggle: true })
  })
  it('National from a drilled home clears the drill and goes national', () => {
    expect(searchForScope('/', sp('map_state=AL'), 'national', az).toString()).toBe('scope=national')
  })
})

import { describe, expect, it } from 'vitest'
import { answeredTown, distinctTowns, namedCity, townLabelOf, typedState, typedZip } from './findMyTown'
import { homeTown } from '../components/home/HomeHero'
import { townDoor } from '../components/home/FindMyTown'

const loc = (city: string, county: string, state = 'AL') => ({ state, county, city })

describe('what the reader typed (#4138)', () => {
  it('reads a ZIP and a ZIP+4, and nothing else as one', () => {
    expect(typedZip(' 35401 ')).toBe('35401')
    expect(typedZip('35401-1234')).toBe('35401')
    for (const t of ['3540', '35401 Main St', 'Tuscaloosa, AL 35401', '']) expect(typedZip(t)).toBeNull()
  })
  it('reads a state typed alone, and lets New York be the city too', () => {
    expect(typedState('alabama')).toBe('AL')
    expect(typedState('al')).toBe('AL')
    for (const t of ['New York', 'Washington', 'Tuscaloosa, AL', 'zz', '']) expect(typedState(t)).toBeNull()
  })
})

describe('the places offered', () => {
  it('offers each place once and names it with its state', () => {
    const towns = distinctTowns([
      { label: 'a', loc: loc('Tuscaloosa', 'Tuscaloosa County') },
      { label: 'b', loc: loc('Tuscaloosa', 'Tuscaloosa County') },
      { label: 'c', loc: loc('', 'Tuscaloosa County') },
    ])
    expect(towns.map((t) => t.label)).toEqual(['Tuscaloosa, AL (Tuscaloosa County)', 'Tuscaloosa County, AL'])
    expect(townLabelOf({ ...loc('', ''), granularity: 'state' })).toBe('Alabama')
  })
  it('opens the city that was named, and asks when the name fits several states or a county was typed', () => {
    const city = { label: 'city', loc: loc('Tuscaloosa', 'Tuscaloosa County') }
    const county = { label: 'county', loc: loc('', 'Tuscaloosa County') }
    expect(namedCity('tuscaloosa, AL', [city, county])).toBe(city)
    expect(namedCity('Tuscaloosa County', [city, county])).toBeNull()
    const springfields = ['IL', 'MA'].map((st) => ({ label: st, loc: loc('Springfield', 'A County', st) }))
    expect(namedCity('Springfield', springfields)).toBeNull()
    expect(namedCity('Springfield', [springfields[0]!, { label: 'x', loc: loc('Other', 'B County', 'MA') }])).toBeNull()
  })
  it('waits for every answer of a split ZIP', () => {
    const lookup = {
      zip: '00000',
      available: true,
      resolved: [],
      special_districts: [],
      questions: [{ layer: 'place', choices: [{ jurisdiction_id: 'x', name: 'Testville', population_share: 0.5 }] }],
    }
    expect(answeredTown(loc('', 'Test County'), lookup, {})).toBeNull()
    expect(answeredTown(loc('', 'Test County'), lookup, { place: 'x' })?.city).toBe('Testville')
  })
})

describe('where a place opens', () => {
  it('opens the town, the county outside a city, or the list of a state', () => {
    expect(townDoor(loc('Tuscaloosa', 'Tuscaloosa County'))).toBe('/your-town?state=AL&city=Tuscaloosa')
    expect(townDoor(loc('', 'Tuscaloosa County'))).toBe('/your-town?state=AL&city=Tuscaloosa+County')
    expect(townDoor(loc('', ''))).toBe('/jurisdictions?state=AL')
  })
  it('shows the reader\u2019s town on home, never for National, a whole state or a drilled map', () => {
    const saved = loc('Tuscaloosa', 'Tuscaloosa County')
    const at = (q: string) => homeTown(new URLSearchParams(q), saved)
    expect(at('')).toEqual({ stateCode: 'AL', name: 'Tuscaloosa' })
    expect(at('map_state=GA')).toEqual({ stateCode: 'AL', name: 'Tuscaloosa' })
    expect(at('state=GA&city=Athens')).toEqual({ stateCode: 'GA', name: 'Athens' })
    expect(at('scope=national')).toBeNull()
    expect(at('state=GA')).toBeNull()
    expect(homeTown(new URLSearchParams(), null)).toBeNull()
    expect(homeTown(new URLSearchParams(), { state: 'AL' })).toBeNull()
  })
})

import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { looksLikeStreetAddress, resolveQueryToChoices } from './resolvePlace'
import { answeredTown, distinctTowns, inTypedState, knownZipTowns, namedCity, placeOnly, townLabelOf, typedState, typedZip } from './findMyTown'
import { homeTown } from '../components/home/HomeHero'
import { townDoor, whichPlace } from '../components/home/FindMyTown'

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
  it('leaves a ZIP\u2019s neighbourhoods out, keeps a city when the check fails, and offers the county', async () => {
    const locs = ['Testville', 'Nowhere Place', 'Slowtown', ''].map((c) => loc(c, 'Test County'))
    const lookup = async (by: { city?: string }) => {
      if (by.city === 'Slowtown') throw new Error('down')
      return by.city === 'Testville' ? ({ name: 'Testville' } as never) : null
    }
    expect((await knownZipTowns(locs, lookup as never)).map((t) => t.label)).toEqual(['Testville, AL', 'Slowtown, AL', 'Outside a city, in Test County'])
  })
  it('says so when it only knows a ZIP\u2019s county, rather than asking which one of one', () => {
    const county = { label: 'Outside a city, in Test County', loc: loc('', 'Test County') }
    expect(whichPlace([county], '00000')).toContain('We don\u2019t know which city ZIP code 00000 is in')
    expect(whichPlace([county, { label: 'Testville, AL', loc: loc('Testville', '') }], '00000')).toContain('Which one is home?')
    expect(whichPlace([county])).toBe('Which one is yours?')
  })
  it('keeps to the state the reader typed', () => {
    const towns = distinctTowns([
      { label: 'a', loc: loc('Lexington', 'Middlesex County', 'MA') },
      { label: 'b', loc: loc('Lexington', 'Fayette County', 'KY') },
      { label: 'c', loc: loc('Lexington', '', 'NY') },
    ])
    const states = (text: string) => inTypedState(text, towns).map((t) => t.loc.state)
    expect(states('Lexington, MA')).toEqual(['MA'])
    expect(states('Lexington, Kentucky 40507')).toEqual(['KY'])
    expect(states('Lexington, New York')).toEqual(['NY'])
    expect(states('Lexington')).toEqual(['MA', 'KY', 'NY'])
    expect(states('Lexington, AL')).toEqual(['MA', 'KY', 'NY'])
  })
  it('waits for the answer of a split ZIP, then names the town and its record', () => {
    const lookup = {
      zip: '00000',
      available: true,
      resolved: [{ layer: 'county', jurisdiction_id: 'c', name: 'Test County', state_code: 'AL' }],
      special_districts: [],
      questions: [
        {
          layer: 'place',
          choices: [
            { jurisdiction_id: 'x', name: 'Testville', state_code: 'AL', population_share: 0.5 },
            { jurisdiction_id: 'c', name: 'Test County (unincorporated)', state_code: 'AL', population_share: 0.5 },
          ],
        },
        { layer: 'school_district', choices: [{ jurisdiction_id: 's', name: 'Test Schools', population_share: 0.5 }] },
      ],
    }
    const asked = placeOnly(lookup)!
    expect(asked.questions.map((q) => q.layer)).toEqual(['place'])
    expect(answeredTown(asked, {})).toBeNull()
    expect(answeredTown(asked, { place: 'x' })).toEqual({ state: 'AL', county: 'Test County', city: 'Testville', jurisdiction_id: 'x' })
    expect(answeredTown(asked, { place: 'c' })).toMatchObject({ city: '', county: 'Test County', granularity: 'county', jurisdiction_id: 'c' })
    expect(placeOnly({ ...lookup, available: false })).toBeNull()
    expect(placeOnly({ ...lookup, questions: [] })).toBeNull()
  })
})

describe('where a place opens', () => {
  it('opens the town, the county outside a city, or the list of a state', () => {
    expect(townDoor(loc('Tuscaloosa', 'Tuscaloosa County'))).toBe('/your-town?state=AL&city=Tuscaloosa')
    expect(townDoor(loc('', 'Tuscaloosa County'))).toBe('/your-town?state=AL&city=Tuscaloosa+County')
    expect(townDoor(loc('', ''))).toBe('/jurisdictions?state=AL')
    expect(townDoor({ ...loc('Twinton', ''), jurisdiction_id: 'twin_town' })).toBe('/jurisdiction/twin_town')
  })
  it('shows the reader\u2019s town on home, never for National, a whole state or a drilled map', () => {
    const saved = loc('Tuscaloosa', 'Tuscaloosa County')
    const at = (q: string) => homeTown(new URLSearchParams(q), saved)
    expect(at('')).toEqual({ stateCode: 'AL', name: 'Tuscaloosa' })
    expect(at('map_state=GA')).toEqual({ stateCode: 'AL', name: 'Tuscaloosa' })
    expect(at('state=GA&city=Athens')).toEqual({ stateCode: 'GA', name: 'Athens' })
    expect(at('scope=national')).toBeNull()
    expect(at('state=GA')).toBeNull()
    const withId = { ...saved, jurisdiction_id: 'x' }
    expect(homeTown(new URLSearchParams(), withId)?.id).toBe('x')
    expect(homeTown(new URLSearchParams('state=al&city=tuscaloosa'), withId)?.id).toBe('x')
    expect(homeTown(new URLSearchParams('state=GA&city=Tuscaloosa'), withId)?.id).toBeUndefined()
    expect(homeTown(new URLSearchParams(), null)).toBeNull()
    expect(homeTown(new URLSearchParams(), { state: 'AL' })).toBeNull()
  })
})

describe('finding a town never asks for a street address (#4306)', () => {
  it('knows a street address from a town or a ZIP', () => {
    for (const t of ['123 Main St', '12345 Oak Ave, Tuscaloosa, AL', '12B Elm Street', ' 7 Rue']) expect(looksLikeStreetAddress(t), t).toBe(true)
    for (const t of ['35401', '35401-1234', 'Tuscaloosa, AL 35401', 'Tuscaloosa County', 'Ward 3', '']) expect(looksLikeStreetAddress(t), t).toBe(false)
  })
  it('never sends one to the geocoder', async () => {
    expect(await resolveQueryToChoices('123 Main St, Tuscaloosa')).toEqual([])
  })
  it('is not offered in any of the boxes', () => {
    for (const f of ['home/FindMyTown', 'AddressLookup', 'LocationPickerDialog', 'MoneyGameModal']) {
      const src = readFileSync(new URL(`../components/${f}.tsx`, import.meta.url), 'utf8')
      expect(src, f).not.toMatch(/full address|enter (your|a new|an) address|street address instead|123 Main/i)
    }
  })
})

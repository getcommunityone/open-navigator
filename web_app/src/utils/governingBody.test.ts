// #244: plain words for the governing-body lookup. Test-only responses: nothing here is served.
import { describe, expect, it } from 'vitest'
import { bodyHref, describeGoverningBody, pointToSend, type GoverningBodyResponse } from './governingBody'

const city = { jurisdiction_id: 'muni_0177256', name: 'Tuscaloosa city', jurisdiction_type: 'municipality', geoid: '0177256', state_code: 'AL' }
const county = { jurisdiction_id: 'county_01125', name: 'Tuscaloosa County', jurisdiction_type: 'county', geoid: '01125', state_code: 'AL' }
const base: GoverningBodyResponse = {
  matched_address: '2201 UNIVERSITY BLVD, TUSCALOOSA, AL, 35401',
  governing: city,
  county,
  unincorporated: false,
  basis: 'incorporated_place',
  source: 'U.S. Census Geocoder',
}

describe('describeGoverningBody', () => {
  it('inside city limits: the city governs, the county keeps county matters', () => {
    const a = describeGoverningBody(base)!
    expect(a.headline).toBe('Tuscaloosa city governs this address')
    expect(a.why).toContain('inside the limits of Tuscaloosa city')
    expect(a.countyLine).toContain('Tuscaloosa County governs county matters')
    expect(a.href).toBe('/jurisdiction/muni_0177256/meetings')
    expect(a.countyHref).toBe('/jurisdiction/county_01125/meetings')
  })

  it('unincorporated land: the county governs, with no second county line', () => {
    const a = describeGoverningBody({ ...base, governing: county, unincorporated: true, basis: 'county' })!
    expect(a.headline).toBe('Tuscaloosa County governs this address')
    expect(a.why).toContain('unincorporated')
    expect(a.countyLine).toBeNull()
    expect(a.countyHref).toBeNull()
  })

  it('a town or township outside any city', () => {
    const town = { jurisdiction_id: null, name: 'Example township', geoid: '2600100000', state_code: 'MI' }
    const a = describeGoverningBody({ ...base, governing: town, basis: 'town_or_township', unincorporated: true })!
    expect(a.why).toContain('outside any city')
    expect(a.href).toBeNull() // not in our jurisdictions table: no guessed link
  })

  it('no match is null, never a guess', () => {
    expect(describeGoverningBody({ ...base, governing: null, county: null, basis: null, unincorporated: null, matched_address: null })).toBeNull()
    expect(describeGoverningBody(null)).toBeNull()
  })

  it('a point has no address, so the words say where you are (#4312)', () => {
    const a = describeGoverningBody({ ...base, matched_address: null })!
    expect(a.headline).toBe('Tuscaloosa city governs where you are')
    expect(a.why).toContain('You are inside the limits')
    expect(`${a.headline} ${a.why}`).not.toContain('address')
  })

  it('sends a rounded point, and none when the device is only roughly right (#4312)', () => {
    expect(pointToSend({ latitude: 33.123456, longitude: -87.654321, accuracy: 20 })).toEqual({ latitude: 33.1235, longitude: -87.6543 })
    for (const accuracy of [251, 5000, NaN]) expect(pointToSend({ latitude: 33.1, longitude: -87.6, accuracy })).toBeNull()
  })

  it('links only bodies we hold', () => {
    expect(bodyHref(null)).toBeNull()
    expect(bodyHref({ ...city, jurisdiction_id: 'a/b' })).toBe('/jurisdiction/a%2Fb/meetings')
  })
})

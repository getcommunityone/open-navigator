// #4340: the census map finds places, never a street address. Test-only results: nothing here is served.
import { describe, expect, it } from 'vitest'
import { classifyGranularity } from './MapPlaceSearch'

const hit = (over: object) => ({ osm_id: 1, osm_type: 'relation', lat: '0', lon: '0', display_name: 'x', ...over })

describe('what the census map search offers', () => {
  it('a state, a county, a city or a ZIP code', () => {
    expect(['state', 'county', 'city', 'town', 'postcode'].map((t) => classifyGranularity(hit({ addresstype: t })))).toEqual(['state', 'county', 'place', 'place', 'place'])
  })
  it('never a house, a street or a building', () => {
    const address = { state: 'Alabama', county: 'Test County', city: 'Testville' }
    for (const s of [
      { addresstype: 'road', class: 'highway', address: { ...address, road: 'Main Street' } },
      { addresstype: 'place', class: 'place', type: 'house', address: { ...address, house_number: '1', road: 'Main Street' } },
      { addresstype: 'amenity', class: 'amenity', address: { ...address, amenity: 'Cafe' } },
      { addresstype: 'building', class: 'building', address },
    ]) expect(classifyGranularity(hit(s))).toBeNull()
  })
})

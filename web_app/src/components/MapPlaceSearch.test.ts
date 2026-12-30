// #4340, #5639: the place search finds places; a street address goes only to its own lookup, on Enter. Test-only results: nothing here is served.
import { createElement } from 'react'
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import MapPlaceSearch, { classifyGranularity } from './MapPlaceSearch'

const hit = (over: object) => ({ osm_id: 1, osm_type: 'relation', lat: '0', lon: '0', display_name: 'x', ...over })

describe('what the map’s place search offers', () => {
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

describe('an address in the search box (#5639)', () => {
  const box = (initialValue: string) => renderToStaticMarkup(createElement(MapPlaceSearch, { onPick: () => {}, initialValue }))
  it('offers to find it and says what happens to it, tied to the box', () => {
    const html = box('1 Test Lane')
    expect(html).toContain('Find this address')
    expect(html).toContain('We don’t keep it')
    expect(html).toContain(`aria-describedby="${/<p id="([^"]+)"/.exec(html)![1]}"`)
    expect(html).toContain('autoComplete="off"')
  })
  it('says nothing about addresses for a town or a ZIP code', () => {
    for (const v of ['', 'Testville', '99999']) expect(box(v)).not.toContain('Find this address')
  })
  it('sends nothing while an address is being typed', () => {
    const src = readFileSync(new URL('./MapPlaceSearch.tsx', import.meta.url), 'utf8')
    expect(src).toMatch(/if \(looksLikeStreetAddress\(v\)\) \{\s*setSuggestions\(\[\]\)\s*setOpen\(true\)\s*return\s*\}/)
    expect(src).toContain('/^\\s*\\d{1,4}\\s*$/.test(query) || looksLikeStreetAddress(query)')
    expect(src.match(/lookUpAddress\(/g)).toHaveLength(1)
  })
})

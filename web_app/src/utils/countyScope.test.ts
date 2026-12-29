// #5385: a county reader's home search is held by county, and the meeting map says what it counted.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { countyStatus } from './countyStatus'
import { townSearchPlace } from './searchSection'

const county = { stateCode: 'AL', name: 'Testville County' }

describe('townSearchPlace', () => {
  it('holds a county reader by county FIPS and keeps the county in the label', () => {
    expect(townSearchPlace(county, { jurisdiction_type: 'county', county_geoid: '01999' })).toEqual({
      stateCode: 'AL',
      city: 'Testville County',
      label: 'Testville County, Alabama',
      countyFips: '01999',
    })
  })

  it('never widens a city to its county, and holds a county by name until its record answers', () => {
    expect(townSearchPlace({ stateCode: 'AL', name: 'Testville' }, { jurisdiction_type: 'city', county_geoid: '01999' }).countyFips).toBeUndefined()
    expect(townSearchPlace(county, undefined)).toMatchObject({ city: 'Testville County' })
  })

  it('search sends the county to the API and keys its results by it', () => {
    const search = readFileSync(new URL('../pages/UnifiedSearch.tsx', import.meta.url), 'utf8')
    expect(search).toContain('params.county_fips = place.countyFips')
    expect(search.match(/selectedCity, place\?\.countyFips, countyOn,/g)).toHaveLength(2)
  })
})

describe('countyStatus (#5385)', () => {
  it('says recorded meetings for "came up" and meetings read for the rest', () => {
    expect(countyStatus('Alabama', 12, 'came_up')).toBe('Alabama · 12 counties with recorded meetings')
    expect(countyStatus('Alabama', 1, 'spoke')).toBe('Alabama · 1 county with meetings read')
  })
})

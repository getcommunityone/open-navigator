import { describe, expect, it } from 'vitest'
import { placesBrowseUrl, placesHandoffMode, type PlacesHandoffInput } from './placesBrowseUrl'

describe('placesBrowseUrl (#646)', () => {
  it('carries only the non-empty params, with levels under the name Places reads', () => {
    expect(placesBrowseUrl()).toBe('/jurisdictions')
    expect(placesBrowseUrl({ q: '  ', state: '' })).toBe('/jurisdictions')
    expect(placesBrowseUrl({ q: 'Tuscaloosa', state: 'AL', jurisdiction_levels: 'city, county' })).toBe(
      '/jurisdictions?q=Tuscaloosa&state=AL&levels=city%2Ccounty',
    )
    expect(placesBrowseUrl({ q: 'St. Mary’s' })).toBe('/jurisdictions?q=St.+Mary%E2%80%99s')
  })
})

describe('placesHandoffMode (#646)', () => {
  const all = ['decisions', 'meetings', 'jurisdictions']
  const base: PlacesHandoffInput = {
    effectiveTab: 'decisions', requestedTab: '', selectedTypes: all, typesNarrowed: false, jurisdictionsTotal: 4, q: 'tuscaloosa',
  }

  it('shows the banner on the Places tab, or when Places is kept in a narrowed type set', () => {
    expect(placesHandoffMode({ ...base, effectiveTab: 'jurisdictions' })).toBe('banner')
    expect(placesHandoffMode({ ...base, typesNarrowed: true, selectedTypes: ['meetings', 'jurisdictions'] })).toBe('banner')
  })

  it('stays quiet on an ordinary search with every type on', () => {
    expect(placesHandoffMode(base)).toBeNull()
    expect(placesHandoffMode({ ...base, jurisdictionsTotal: 0 })).toBeNull()
  })

  it('offers the empty-state link only with a query and 0 place hits', () => {
    expect(placesHandoffMode({ ...base, requestedTab: 'jurisdictions', jurisdictionsTotal: 0 })).toBe('empty')
    expect(placesHandoffMode({ ...base, requestedTab: 'jurisdictions', jurisdictionsTotal: 0, q: ' ' })).toBeNull()
  })

  it('never shows before the counts answer, or when Places is filtered out', () => {
    expect(placesHandoffMode({ ...base, effectiveTab: 'jurisdictions', jurisdictionsTotal: undefined })).toBeNull()
    expect(placesHandoffMode({ ...base, typesNarrowed: true, selectedTypes: ['meetings'] })).toBeNull()
  })
})

import { describe, expect, it } from 'vitest'
import { drawableSites, siteCredit, siteKey, siteTitle, type MapSite } from './siteMarkers'

const s = (o: Partial<MapSite>): MapSite => ({
  id: 'x', name: 'Site', status: 'operating', latitude: 33.2, longitude: -87.5, operator: null, sourceName: 'Epoch AI', license: 'CC BY 4.0', ...o,
})

describe('data center site markers (#2212)', () => {
  const sites = [
    s({ id: 'a', status: 'operating' }),
    s({ id: 'b', status: 'planned' }),
    s({ id: 'c', status: 'planned', sourceName: 'US Data Center Registry (SueDataCenters.org)' }),
    s({ id: 'd', status: 'under_construction' }),
    s({ id: 'e', status: 'cancelled' }),
    s({ id: 'f', status: 'operating', latitude: null }),
  ]

  it('draws only sites with coordinates and a live status', () => {
    expect(drawableSites(sites).map((x) => x.id)).toEqual(['a', 'b', 'c', 'd'])
  })

  it('keys each status drawn, with its count, operating first', () => {
    expect(siteKey(drawableSites(sites)).map((i) => [i.key, i.label, i.shape])).toEqual([
      ['site-operating', 'Data center site, operating (1)', 'diamond'],
      ['site-under_construction', 'Data center site, under construction (1)', 'diamond'],
      ['site-planned', 'Data center site, planned (2)', 'diamond-outline'],
    ])
    expect(siteKey([])).toEqual([])
  })

  it('credits every source and licence drawn', () => {
    expect(siteCredit(drawableSites(sites))).toBe('Sites: Epoch AI; US Data Center Registry (SueDataCenters.org), base data Compute Atlas. CC BY 4.0.')
    expect(siteCredit([])).toBeNull()
  })

  it('names the site, operator and status on hover', () => {
    expect(siteTitle(s({ name: 'Delta Forge 2', operator: 'Applied Digital', status: 'planned' }))).toBe('Delta Forge 2 · Applied Digital · planned data center site')
    expect(siteTitle(s({ name: 'X', operator: null }))).toBe('X · operating data center site')
  })
})

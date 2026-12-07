import { describe, expect, it } from 'vitest'
import { clusterSites, clusterTitle, drawableSites, siteCredit, siteKey, siteTitle, type MapSite } from './siteMarkers'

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

describe('clusterSites (#2245)', () => {
  const p = (id: string, x: number, y: number, status: 'operating' | 'planned' | 'under_construction' = 'operating') => ({ site: { id, status }, x, y })

  it('merges sites within the radius into one numbered cluster at their centre', () => {
    const out = clusterSites([p('a', 0, 0), p('b', 2, 0, 'planned'), p('c', 50, 50)], 5)
    expect(out).toHaveLength(2)
    const big = out.find((c) => c.members.length === 2)!
    expect(big.x).toBe(1)
    expect(big.y).toBe(0)
    expect(big.counts).toEqual({ operating: 1, planned: 1, under_construction: 0 })
    expect(out.find((c) => c.members.length === 1)!.members[0]!.site.id).toBe('c')
  })

  it('merges clusters whose centres drift within the radius, so bubbles do not overlap', () => {
    // a starts a cluster at x=0; c (x=6) is too far, starts its own; b joins a and pulls that centre to x=2, within 5 of c.
    const out = clusterSites([p('a', 0, 0), p('c', 6, 0), p('b', 4, 0)], 5)
    expect(out).toHaveLength(1)
    expect(out[0]!.members).toHaveLength(3)
  })

  it('keeps every site in exactly one cluster', () => {
    const pts = Array.from({ length: 40 }, (_, i) => p(`s${i}`, (i % 8) * 3, Math.floor(i / 8) * 3))
    const out = clusterSites(pts, 4)
    expect(out.reduce((n, c) => n + c.members.length, 0)).toBe(40)
  })

  it('says a cluster’s count by status on hover', () => {
    expect(clusterTitle({ counts: { operating: 3, under_construction: 0, planned: 2 } })).toBe(
      '5 data center sites close together: 3 operating, 2 planned',
    )
  })
})

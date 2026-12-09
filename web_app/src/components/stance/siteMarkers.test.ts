import { describe, expect, it } from 'vitest'
import { clusterSites, clusterTitle, drawableSites, featCentre, siteCredit, siteKey, siteTitle, stateBubbleTitle, stateSiteBubbles, type MapSite } from './siteMarkers'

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

  it('keys each status drawn, with its count, operating first (marks from #2845)', () => {
    expect(siteKey(drawableSites(sites)).map((i) => [i.key, i.label, i.shape])).toEqual([
      ['site-operating', 'Data center site, operating (1)', 'diamond'],
      ['site-construction', 'Data center site, under construction (1)', 'triangle'],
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

describe('stateSiteBubbles (#2253)', () => {
  const at: Record<string, [number, number]> = { VA: [10, 10], TX: [50, 50], DE: [12, 8] }
  const centre = (c: string) => at[c] ?? null
  const s = (stateCode: string | null, status: string) => ({ stateCode, status })

  it('counts sites by state, splits by status and leaves out sites with no state', () => {
    const out = stateSiteBubbles([s('VA', 'operating'), s('VA', 'planned'), s('VA', 'operating'), s('TX', 'under_construction'), s(null, 'operating'), s('VA', 'cancelled')], centre, 10)
    expect(out.map((b) => [b.code, b.n])).toEqual([['VA', 3], ['TX', 1]])
    expect(out[0]!.counts).toEqual({ operating: 2, under_construction: 0, planned: 1 })
    expect(out[0]!.x).toBe(10)
  })

  it('scales circle area with the count and skips states with no centre', () => {
    const many = Array.from({ length: 16 }, () => s('VA', 'operating'))
    const out = stateSiteBubbles([...many, ...Array.from({ length: 4 }, () => s('TX', 'operating')), s('ZZ', 'operating')], centre, 10)
    expect(out.map((b) => b.code)).toEqual(['VA', 'TX'])
    const [va, tx] = out
    expect(va!.r).toBeGreaterThan(tx!.r)
    expect(va!.r / tx!.r).toBeCloseTo(2, 5)
    expect(stateSiteBubbles([...many, ...many, ...many, ...many, s('TX', 'operating')], centre, 10)[1]!.r).toBe(7.5)
  })

  it('says the state, the count and the split on hover', () => {
    expect(stateBubbleTitle('Virginia', { n: 3, counts: { operating: 2, under_construction: 0, planned: 1 } })).toBe('Virginia: 3 data center sites (2 operating, 1 planned)')
  })

  it('finds a shape’s centre from its largest polygon', () => {
    const sq = (x: number, y: number, w: number) => [[[x, y], [x + w, y], [x + w, y + w], [x, y + w]]]
    expect(featCentre({ id: '1', name: 'X', polys: [sq(0, 0, 2), sq(10, 10, 6)], bbox: [0, 0, 16, 16] })).toEqual([13, 13])
  })
})

describe('shelter markers (#2675)', () => {
  const sh = (id: string, state: string | null, lng = -87.5): MapSite => ({ ...s({ id, status: 'shelter', stateCode: state, longitude: lng, sourceName: 'HSD', license: null }), attribution: 'Listing from HSD' })
  const list = [sh('a', 'AL'), sh('b', 'AL'), sh('c', 'GA'), sh('d', null)]
  it('draws shelters with coordinates, and keys them as one kind with the count', () => {
    expect(drawableSites(list)).toHaveLength(4)
    expect(siteKey(list)).toEqual([expect.objectContaining({ key: 'site-shelter', label: 'Shelter (4)' })])
  })
  it('clusters and counts shelters by state, leaving out one with no state', () => {
    const cl = clusterSites(list.map((site, i) => ({ site, x: i * 100, y: 0 })), 10)
    expect(cl).toHaveLength(4)
    const merged = clusterSites(list.map((site) => ({ site, x: 0, y: 0 })), 10)
    expect(merged[0]!.counts.shelter).toBe(4)
    expect(clusterTitle(merged[0]!)).toBe('4 shelters close together')
    const bubbles = stateSiteBubbles(list, () => [0, 0], 1)
    expect(bubbles.map((b) => [b.code, b.n])).toEqual([['AL', 2], ['GA', 1]])
    expect(stateBubbleTitle('Alabama', bubbles[0]!)).toBe('Alabama: 2 shelters')
  })
  it('credits the source’s own attribution', () => {
    expect(siteCredit(list)).toBe('Shelters: Listing from HSD.')
    expect(siteTitle(list[0]!)).toBe('Site · shelter')
  })
})

describe('the national state circles look like the drilled cluster circles (#2801)', () => {
  it('share the cluster fill, and the key swatch uses it', async () => {
    const m = await import('./siteMarkers')
    expect(m.STATE_BUBBLE_FILL).toBe(m.CLUSTER_FILL)
    for (const k of [m.STATE_BUBBLE_KEY, m.SHELTER_STATE_BUBBLE_KEY, m.JOB_STATE_BUBBLE_KEY]) expect(k.color).toBe(m.CLUSTER_FILL)
  })
  it('are never the teal the map colour rule keeps for "for"', async () => {
    const { STATE_BUBBLE_FILL } = await import('./siteMarkers')
    const { BOX_COLORS } = await import('../home/storyColors')
    const teals = ['#2a9d8f', String((BOX_COLORS as Record<string, string>).for ?? '').toLowerCase()]
    expect(teals).not.toContain(STATE_BUBBLE_FILL.toLowerCase())
  })
})

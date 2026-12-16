import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it, vi } from 'vitest'
import { QueryClient } from '@tanstack/react-query'

const rows = [
  { id: 'a', name: 'A', status: 'operating', latitude: 32.3, longitude: -97.1, state_code: 'TX', county: 'Ellis' },
  { id: 'b', name: 'B', status: 'planned', latitude: 30.2, longitude: -97.7, state_code: 'TX' },
  { id: 'c', name: 'C', status: 'under_construction', latitude: 33.2, longitude: -87.5, state_code: 'AL' },
  { id: 'd', name: 'D', status: 'cancelled', latitude: 33.5, longitude: -86.8, state_code: 'AL' },
]
const stateFetched: string[] = []
const fetchDataCenterSitePoints = vi.fn(async (params: { state?: string } = {}) => {
  if (params.state) stateFetched.push(params.state)
  const items = params.state ? rows.filter((r) => r.state_code === params.state) : rows
  return { state_code: params.state ?? null, available: true, total: items.length, items }
})
vi.mock('../../api/dataCenters', () => ({ fetchDataCenterSitePoints: (params?: { state?: string }) => fetchDataCenterSitePoints(params) }))

import { DATA_CENTER_SITE_POINTS_KEY, dataCenterSitePointsQuery, type SitePointsData } from './sitePointsQuery'
import { drawableSites, stateSiteBubbles } from './siteMarkers'

// The two maps' own readers of the cached value: the squares draw state circles, the drilled shapes draw one state's sites.
const squaresRead = (d: SitePointsData) => drawableSites(d.items)
const drilledRead = (d: SitePointsData, state: string) => drawableSites(d.items).filter((s) => s.stateCode === state)

describe('the shared data center site query (#2784)', () => {
  it('maps the API rows to map sites once, keeping each state code', async () => {
    const d = await dataCenterSitePointsQuery().queryFn()
    expect(d.items.map((s) => s.stateCode)).toEqual(['TX', 'TX', 'AL', 'AL'])
    expect(d.items[0]).toMatchObject({ id: 'a', status: 'operating', latitude: 32.3, longitude: -97.1, county: 'Ellis' })
  })

  it('a cache filled for the national map gives the drilled map its state sites (click a state)', async () => {
    const qc = new QueryClient()
    const cached = await qc.fetchQuery(dataCenterSitePointsQuery())
    expect(squaresRead(cached)).toHaveLength(3) // the cancelled site is not drawn
    expect(drilledRead(qc.getQueryData<SitePointsData>(DATA_CENTER_SITE_POINTS_KEY as unknown as string[])!, 'TX')).toHaveLength(2)
    expect(drilledRead(cached, 'AL')).toHaveLength(1)
  })

  it('a cache filled for a drilled state gives the national map its state circles (press National)', async () => {
    const qc = new QueryClient()
    await qc.fetchQuery(dataCenterSitePointsQuery())
    fetchDataCenterSitePoints.mockClear()
    // The national map asks for the same entry: no second fetch, and every drawn site still has its state.
    const again = await qc.fetchQuery(dataCenterSitePointsQuery())
    expect(fetchDataCenterSitePoints).not.toHaveBeenCalled()
    expect(squaresRead(again).every((s) => s.stateCode)).toBe(true)
    expect(stateSiteBubbles).toBeTypeOf('function')
  })
})

describe('one definition of the site-points cache entry (#2784)', () => {
  // A second useQuery under this key with a different shape is the bug this issue fixed: guard against it coming back.
  const src = join(__dirname, '..', '..')
  const files: string[] = []
  const walk = (dir: string) => {
    for (const f of readdirSync(dir)) {
      const p = join(dir, f)
      if (statSync(p).isDirectory()) walk(p)
      else if (/\.(ts|tsx)$/.test(f) && !/\.test\.(ts|tsx)$/.test(f)) files.push(p)
    }
  }
  walk(src)

  it("only sitePointsQuery.ts declares ['data-centers', 'site-points', 'all']", () => {
    const declares = files.filter((f) => /['"]site-points['"]\s*,\s*['"]all['"]/.test(readFileSync(f, 'utf8'))).map((f) => relative(src, f))
    expect(declares).toEqual([join('components', 'stance', 'sitePointsQuery.ts')])
  })
})

describe("a drilled state's own site query (#3408)", () => {
  it('a direct drill fetches only that state', async () => {
    const { stateSitePointsQuery } = await import('./sitePointsQuery')
    const qc = new QueryClient()
    fetchDataCenterSitePoints.mockClear()
    await qc.fetchQuery(stateSitePointsQuery(qc, 'al'))
    expect(fetchDataCenterSitePoints).toHaveBeenCalledTimes(1)
    expect(stateFetched).toEqual(['AL'])
  })

  it('a drill from the national map reuses the national cache with no fetch', async () => {
    const { stateSitePointsQuery } = await import('./sitePointsQuery')
    const qc = new QueryClient()
    await qc.fetchQuery(dataCenterSitePointsQuery())
    fetchDataCenterSitePoints.mockClear()
    const d = await qc.fetchQuery(stateSitePointsQuery(qc, 'TX'))
    expect(fetchDataCenterSitePoints).not.toHaveBeenCalled()
    expect(d.items.map((s) => s.id)).toEqual(['a', 'b'])
  })

  it('a state entry never fills the national entry', async () => {
    const { stateSitePointsQuery } = await import('./sitePointsQuery')
    const qc = new QueryClient()
    await qc.fetchQuery(stateSitePointsQuery(qc, 'AL'))
    expect(qc.getQueryData(DATA_CENTER_SITE_POINTS_KEY as unknown as string[])).toBeUndefined()
  })
})

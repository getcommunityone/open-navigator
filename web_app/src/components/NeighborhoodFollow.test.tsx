// #4216: follow my neighborhood. Test-only areas: nothing here is served.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import NearHomePage, { NEIGHBORHOOD_UNAVAILABLE, NearHomeResult } from '../pages/NearHomePage'
import { forgetDecisions, neighborhoodKey, type Neighborhood } from '../lib/myNeighborhood'
import { distanceLabel, withinMiles, type NearHome } from '../utils/nearHome'
import NeighborhoodFollow, { FOLLOWING, WHAT_WE_SAVE } from './NeighborhoodFollow'

const auth = vi.hoisted(() => ({ user: null as { id: number } | null }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ user: auth.user, isLoading: false, login: () => {} }) }))

const GEOID = '990010001001'
const near: NearHome = {
  matched: true, scope: 'neighborhood', radius_miles: 3.4, block_group_geoid: GEOID,
  governing: { jurisdiction_id: 'testville_1', name: 'Testville', geoid: '9900100' }, county: null,
  counts: { food: 1, jobs: 0 },
  items: [{ kind: 'food', id: 'f1', name: 'Test Pantry', detail: null, phone: null, day: null, distance_miles: 0.4, location_is_approximate: false, source_url: null }],
  unavailable: [], left_out: 'We measure from the middle.',
}
const html = (el: JSX.Element, saved?: Neighborhood) => {
  const qc = new QueryClient()
  if (saved) qc.setQueryData(neighborhoodKey(7), saved)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{el}</MemoryRouter>
    </QueryClientProvider>,
  )
}
beforeEach(() => {
  auth.user = null
})

describe('following a neighborhood', () => {
  it('says what is saved, and never shows the area’s number', () => {
    const out = html(<NeighborhoodFollow geoid={GEOID} />)
    expect(out).toContain(WHAT_WE_SAVE)
    expect(out).toContain('>Save as My block</button>')
    expect(out).not.toContain(GEOID)
  })

  it('a reader who follows this area can stop, and one who follows another can switch', () => {
    auth.user = { id: 7 }
    const same = html(<NeighborhoodFollow geoid={GEOID} />, { following: true, block_group_geoid: GEOID, near: null })
    expect(same).toContain(FOLLOWING)
    expect(same).toContain('href="/?scope=block"')
    expect(same).toContain('Stop following')
    const other = html(<NeighborhoodFollow geoid={GEOID} />, { following: true, block_group_geoid: '990010001002', near: null })
    expect(other).toContain('Use this one instead')
  })

  it('the page opens on the saved neighborhood, measured from its middle', () => {
    auth.user = { id: 7 }
    const out = html(<NearHomePage />, { following: true, block_group_geoid: GEOID, near })
    expect(out).toContain('Your neighborhood')
    expect(out).toContain('within 3.4 miles of the middle of the neighborhood you follow')
    expect(out).toContain('0.4 miles from the middle')
    expect(out).toContain('We have no job centers on record within 3.4 miles.')
    expect(out).toContain('Stop following')
    expect(out).not.toMatch(/your home<|miles away/)
    expect(html(<NearHomePage />, { following: true, block_group_geoid: GEOID, near: null })).toContain(NEIGHBORHOOD_UNAVAILABLE)
    expect(html(<NearHomePage />, { following: false, block_group_geoid: null, near: null })).not.toContain('Stop following')
  })

  it('sends the area and nothing else', () => {
    const src = readFileSync(new URL('../lib/myNeighborhood.ts', import.meta.url), 'utf8')
    expect(src).toContain('api.put<Neighborhood>(NEIGHBORHOOD_URL, { block_group_geoid })')
    expect(src).toContain("track('follow', { content_type: 'neighborhood' })")
    expect(src).not.toMatch(/localStorage|sessionStorage/)
  })

  it('forgets the old area on Home when the reader switches or stops (#5947)', () => {
    const qc = new QueryClient()
    for (const kinds of [undefined, 'none', 'decision'] as const) qc.setQueryData(neighborhoodKey(7, kinds), { following: true })
    qc.setQueryData(neighborhoodKey(8, 'decision'), { following: true })
    forgetDecisions(qc, 7)
    for (const kinds of ['none', 'decision'] as const) expect(qc.getQueryData(neighborhoodKey(7, kinds))).toBeUndefined()
    expect(qc.getQueryData(neighborhoodKey(7))).toBeDefined()
    expect(qc.getQueryData(neighborhoodKey(8, 'decision'))).toBeDefined()
    const src = readFileSync(new URL('../lib/myNeighborhood.ts', import.meta.url), 'utf8')
    expect(src.match(/^ {6}forgetDecisions\(qc, userId\)$/gm)).toHaveLength(2) // follow and stop
  })

  it('words', () => {
    expect([withinMiles(1), withinMiles(null), withinMiles(2.5)]).toEqual(['within a mile', 'within a mile', 'within 2.5 miles'])
    expect(distanceLabel(0, 'neighborhood')).toBe('In the middle of your neighborhood')
    expect(html(<NearHomeResult data={{ ...near, scope: 'mile', radius_miles: 1 }} />)).toContain('0.4 miles away')
  })
})

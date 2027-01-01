// @vitest-environment node
// "My block" on Home (#5624). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn() } }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: null }) }))

import type { Neighborhood } from '../../lib/myNeighborhood'
import { BlockFeedView } from './BlockFeed'

const AREA = '011250101001'
const decision = (id: string, over = {}) => ({ kind: 'decision', id, name: `Test decision ${id}`, detail: 'Testville · Approved', day: '2026-12-01', distance_miles: 0.4, location_is_approximate: false, ...over })
const near = (over = {}) => ({ matched: true, scope: 'neighborhood', radius_miles: 1, counts: { decision: 1 }, items: [decision('a')], unavailable: [], governing: { jurisdiction_id: 'testville_1', name: 'Testville' }, ...over })
const saved = (n: unknown) => ({ following: true, block_group_geoid: AREA, near: n }) as unknown as Neighborhood
const view = (p: Partial<Parameters<typeof BlockFeedView>[0]>) => renderToStaticMarkup(<MemoryRouter><BlockFeedView saved={undefined} failed={false} near={undefined} town="Testville" {...p} /></MemoryRouter>)
const draw = (s: Neighborhood | undefined, failed = false) => view({ saved: s, failed, near: s ? (s.near ?? null) : undefined })

describe('My block', () => {
  it('lists the decisions around the saved neighborhood, each opening our page, and says how far it looks', () => {
    const html = draw(saved(near({ counts: { decision: 12 }, items: [decision('a'), decision('b', { distance_miles: null, location_is_approximate: true }), { ...decision('c'), kind: 'food', name: 'Test pantry' }] })))
    expect(html).toContain('Recent decisions · My block</h2>')
    expect(html).toContain('The newest 2 of 12 decisions on record within a mile of the middle of your neighborhood.')
    expect([...html.matchAll(/href="(\/decisions\/[^"]+)"/g)].map((m) => m[1])).toEqual(['/decisions/a', '/decisions/b'])
    expect(html).toContain('Testville · Approved · 0.4 miles from the middle')
    expect(html).toContain('Testville · Approved · Approximate location')
    expect(html).not.toContain('Test pantry')
    expect(html).not.toContain(AREA)
  })

  it('with none on record says so and offers the town, never another place’s decisions', () => {
    const html = draw(saved(near({ counts: { decision: 0 }, items: [] })))
    expect(html).toContain('We have no decisions on record within a mile of the middle of your neighborhood.')
    expect(html).toMatch(/<a [^>]*href="\/\?scope=towns"[^>]*>See decisions in Testville<\/a>/)
    expect(html).not.toContain('block-cards')
  })

  it('with no neighborhood saved, offers to choose one and says what is saved', () => {
    const html = draw({ following: false } as Neighborhood)
    expect(html).toMatch(/<a [^>]*href="\/near-home"[^>]*>Choose my neighborhood<\/a>/)
    expect(html).toContain('never your address')
  })

  it('signed out, opens the one-time look and says what each way shows', () => {
    const html = view({ signedOut: true })
    expect(html).toMatch(/<a [^>]*href="\/near-home"[^>]*>See what’s near me<\/a>/)
    // A ZIP code lists places and no decisions (`POST /api/near-home`), so the card never promises them for one.
    expect(html).toContain('Your location adds decisions within a mile.')
    expect(html).toContain('No account needed.')
  })

  it('draws what is around the reader while the decisions are still loading, and when they fail (#6054)', () => {
    const around = <p>Test parks</p>
    const loading = view({ saved: saved(near({ counts: {}, items: [] })), around })
    expect(loading).toContain('Test parks')
    expect(loading).toContain('Loading the decisions near you')
    expect(loading).not.toContain('no decisions on record')
    const failed = view({ saved: saved(near({ counts: {}, items: [] })), around, nearFailed: true })
    expect(failed).toContain('Test parks')
    expect(failed).toContain('role="alert"')
  })

  it('says a failure is a failure, not "none"', () => {
    for (const html of [draw(undefined, true), draw(saved(near({ counts: {}, items: [], unavailable: ['decision'] }))), draw(saved(null))]) {
      expect(html).toContain('role="alert"')
      expect(html).not.toContain('no decisions on record')
    }
  })
})

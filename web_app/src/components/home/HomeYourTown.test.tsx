// #4278: home offers the town's weekly email, and only where there is one.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))

const comingUp = vi.hoisted(() => ({ value: { items: [] as object[], isPending: false, isError: false } }))
vi.mock('../../hooks/useTownComingUp', () => ({ useTownComingUp: () => comingUp.value }))

import HomeYourTown from './HomeYourTown'

const place = { jurisdiction_id: 't_1', name: 'Testville', state_code: 'AL', jurisdiction_type: 'city' }
const draw = (found: typeof place | null, editions: object[]) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['newsletter', 'status'], { available: true })
  qc.setQueryData(['place', 'by-name', 'AL', 'Testville'], found)
  qc.setQueryData(['editions', 'list', 't_1', 'live'], { editions })
  return renderToStaticMarkup(
    <MemoryRouter>
      <QueryClientProvider client={qc}>
        <HomeYourTown town={{ stateCode: 'AL', name: 'Testville' }} />
      </QueryClientProvider>
    </MemoryRouter>,
  )
}
const edition = { jurisdiction_id: 't_1', week_start: '2026-12-07', week_end: '2026-12-13', item_count: 3 }

describe('Our Town Weekly on home (#4278, #5131)', () => {
  it('a town with an edition: consistent Your Town and Our Town Weekly labels, one address field, and a way to read it first', () => {
    const html = draw(place, [edition])
    expect(html).toContain('Open Your Town')
    expect(html).not.toContain('Open Testville’s page')
    expect(html).toContain('Get Our Town Weekly')
    expect(html).not.toContain('Get Testville’s week by email')
    expect(html.match(/type="email"/g)).toHaveLength(1)
    expect(html).toContain('href="/this-week/t_1"')
  })
  it('no edition, or no page for the town: no box', () => {
    expect(draw(place, [])).toContain('home-follow')
    expect(draw(place, [])).not.toContain('home-weekly')
    expect(draw(null, [edition])).not.toContain('home-weekly')
    expect(draw(null, [edition])).not.toContain('home-follow')
  })
})

describe('Coming up on home', () => {
  it('lists every meeting the town page lists, so the two totals match (#5103)', () => {
    comingUp.value = {
      items: [1, 2, 3, 4, 5].map((n) => ({ key: `m${n}`, title: `Meeting ${n}`, href: null, hrefLabel: 'View the agenda', date: '2026-12-29', details: [], canceled: false })),
      isPending: false,
      isError: false,
    }
    expect(draw(place, [])).toContain('of 5')
  })
})

// #4145: Places' minimum population and website filters come from the URL, are named on the page, and reach the query.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../components/PlaceClusterMap', () => ({ default: () => null }))

import JurisdictionsSearch from './JurisdictionsSearch'

function render(url: string, key?: unknown[], total = 0) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  if (key)
    qc.setQueryData(key, {
      query: '',
      total_results: total,
      results: { jurisdictions: [] },
      pagination: { page: 1, limit: 20, offset: 0, total_pages: Math.ceil(total / 20), has_next: total > 20, has_prev: false },
      filters: {},
    })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <JurisdictionsSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const key = (over: { min?: number; website?: boolean; state?: string }) => [
  'jurisdictions-search', '', [], over.state ?? '', '', '', '', '', '', over.min ?? 0, over.website ?? false, 1,
]

describe('Places filters', () => {
  it('a minimum population runs on its own, is named, and says what it leaves out', () => {
    const h = render('/jurisdictions?min_population=50000', key({ min: 50000 }), 3103)
    expect(h).toContain('3,103 jurisdictions')
    expect(h).toContain('50,000 or more people')
    expect(h).toContain('Towns and special districts have no population on record, so a minimum leaves them out.')
    expect(h).toContain('not this map')
  })

  it('has a website runs on its own and is named', () => {
    const h = render('/jurisdictions?has_website=true', key({ website: true }), 38421)
    expect(h).toContain('38,421 jurisdictions')
    expect(h).toContain('With a website on record.')
  })

  it('with neither filter, neither is named', () => {
    const h = render('/jurisdictions?state=AL', key({ state: 'AL' }), 5)
    expect(h).not.toContain('no population on record')
    expect(h).not.toContain('With a website on record.')
    expect(h).not.toContain('not this map')
  })
})

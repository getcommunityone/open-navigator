// #4144: the Search state filter lists every state, and shows the state the URL asks for.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have; the filter doesn't use it.
vi.mock('../components/DocumentViewer', () => ({ default: () => null }))

import { STATE_CODES } from '../lib/usStates'
import UnifiedSearch from './UnifiedSearch'

function stateFilter(search: string): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[{ pathname: '/search', search, state: { openSearchFilters: true } }]}>
        <UnifiedSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const found = /<select id="search-state-filter"[\s\S]*?<\/select>/.exec(html)
  expect(found, 'the state filter').not.toBeNull()
  return found![0]
}

describe('Search state filter', () => {
  it('lists all 50 states and DC', () => {
    const select = stateFilter('')
    for (const code of STATE_CODES) expect(select).toContain(`value="${code}"`)
    expect(select.match(/<option/g)).toHaveLength(STATE_CODES.length + 1)
  })

  it('shows the state in the URL as selected', () => {
    expect(stateFilter('?state=TX')).toMatch(/<option value="TX" selected="">Texas<\/option>/)
  })
})

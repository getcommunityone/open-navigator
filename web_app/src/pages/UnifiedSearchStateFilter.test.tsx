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

function page(search: string): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[{ pathname: '/search', search, state: { openSearchFilters: true } }]}>
        <UnifiedSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function stateFilter(search: string): string {
  const html = page(search)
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

describe('Filters in use (#4267)', () => {
  const chips = (search: string) => [...page(search).matchAll(/aria-label="Remove ([^"]+)"/g)].map((m) => m[1])

  it('names every filter in the address, each with its own way off', () => {
    expect(
      chips('?q=zoning&state=AL&city=Tuscaloosa&cause_id=environment&document_type=minutes&types=bills,meetings&full_text=true&sort=date_desc&org_type=nonprofit'),
    ).toEqual(['Alabama', 'Tuscaloosa', 'Showing: Bills and Meetings', 'Documents: Minutes', 'Cause: Environment', 'Full text', 'Sorted: Newest first'])
  })

  it('a filter that can’t search on its own still leaves something to do', () => {
    for (const search of ['?sort=date_desc', '?document_type=minutes', '?types=none']) expect(page(search)).toContain('search-start')
  })

  it('shows none when nothing is filtered', () => {
    expect(chips('?q=zoning')).toEqual([])
  })

  it('names a date range by its days, and says what it leaves out (#4268)', () => {
    expect(chips('?q=zoning&date_from=2026-06-01&date_to=2026-11-30')).toEqual(['Jun 1, 2026 to Nov 30, 2026'])
    expect(page('?q=zoning&date_from=2026-06-01')).toContain('other kinds of result are left out')
    expect(page('?q=zoning')).not.toContain('dates-note')
  })

  it('reads the state from an older place link', () => {
    const details = encodeURIComponent(JSON.stringify([{ type: 'City', name: 'Tuscaloosa' }, { type: 'State', name: 'Alabama' }]))
    expect(chips(`?jurisdiction_details=${details}`).slice(0, 2)).toEqual(['Alabama', 'Tuscaloosa'])
  })

  it('offers searches and lookups before a search, and not over results', () => {
    expect(page('')).toContain('href="/who-governs"')
    expect(page('?q=zoning')).not.toContain('href="/who-governs"')
  })
})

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

describe('Filters in use (#4267, #5123)', () => {
  const chips = (search: string) => [...page(search).matchAll(/aria-label="Remove ([^"]+)"/g)].map((m) => m[1])

  it('names non-place filters in the address without repeating state/city from the header', () => {
    expect(
      chips('?q=zoning&state=AL&city=Tuscaloosa&cause_id=environment&document_type=minutes&types=bills,meetings&full_text=true&sort=date_desc&org_type=nonprofit'),
    ).toEqual(['Showing: Bills and Meetings', 'Documents: Minutes', 'Cause: Environment', 'Full text', 'Sorted: Newest first'])
  })

  it('keeps state and city out of FilterChips and the Filters button count badge (#5123)', () => {
    const html = page('?q=housing&state=AL&city=Tuscaloosa')
    expect(chips('?q=housing&state=AL&city=Tuscaloosa')).toEqual([])
    expect(html).not.toContain('data-testid="filter-chips"')
    expect(html).not.toMatch(/<span>Filters<\/span>\s*<span[^>]*>\d+<\/span>/)
  })

  it('still lets the reader widen the city to the whole state from the Filters drawer (#5123)', () => {
    const city = /<div data-testid="search-city-filter">[\s\S]*?<\/button>/.exec(page('?q=housing&state=AL&city=Tuscaloosa'))
    expect(city, 'the city row in the Filters drawer').not.toBeNull()
    expect(city![0]).toContain('Tuscaloosa')
    expect(city![0]).toContain('Search all of Alabama')
    expect(page('?q=housing&state=AL')).not.toContain('data-testid="search-city-filter"')
  })

  it('omits the Ask meetings header link and Datamuse related-searches strip (#5123)', () => {
    const html = page('?q=housing&state=AL&city=Tuscaloosa')
    expect(html).not.toContain('Ask meetings')
    expect(html).not.toContain('via Datamuse')
    expect(html).not.toContain('Related searches:')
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

  it('reads the state from an older place link into the state filter without duplicating chips', () => {
    const details = encodeURIComponent(JSON.stringify([{ type: 'City', name: 'Tuscaloosa' }, { type: 'State', name: 'Alabama' }]))
    expect(stateFilter(`?jurisdiction_details=${details}`)).toMatch(/<option value="AL" selected="">Alabama<\/option>/)
    expect(chips(`?jurisdiction_details=${details}`)).toEqual(['2 levels of government', 'Showing: Organizations'])
  })

  it('offers searches and lookups before a search, and not over results', () => {
    expect(page('')).toContain('href="/who-governs"')
    expect(page('?q=zoning')).not.toContain('href="/who-governs"')
  })

  it('renders a uniform Home › Search breadcrumb carrying scope back to Home without repeating state/city (#5177, #5189)', () => {
    const html = page('?q=housing&state=AL&city=Tuscaloosa')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    const crumbText = crumbs.replace(/<[^>]+>/g, '')
    expect(html).toContain('data-testid="search-crumbs"')
    expect(crumbs).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(crumbs).toMatch(/aria-current="page"[^>]*>Search<\/span>/)
    expect(crumbText).not.toContain('Alabama')
    expect(crumbText).not.toContain('Tuscaloosa')
    expect(html).not.toContain('Back to home')
  })

  it('keeps a Filters button on phones when the tab counts are not in, e.g. the Local laws tab (#5177 review)', () => {
    // Local laws shows its own list (NO_ROWS stands in for search results) and no tab counts render, so the inline
    // phone button beside Sort never appears: the header button must stay visible below `sm`.
    for (const search of ['?tab=legislation&state=AL', '?q=housing&state=AL']) {
      const html = page(search)
      const buttons = [...html.matchAll(/<button[^>]*aria-haspopup="dialog"[^>]*class="([^"]*)"[^>]*>[\s\S]*?<\/button>/g)]
        .filter((m) => m[0].includes('Filters'))
        .map((m) => m[1])
      expect(buttons.length, search).toBeGreaterThan(0)
      expect(buttons.some((cls) => /(^|\s)hidden sm:flex(\s|$)/.test(cls)), search).toBe(false)
    }
  })
})

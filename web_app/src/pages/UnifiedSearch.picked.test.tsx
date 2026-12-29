// @vitest-environment node
// #5568: a picked kind opens without waiting for the other kinds' counts. The numbers here are test fixtures.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have.
vi.mock('../components/DocumentViewer', () => ({ default: () => null }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false, isLoading: false }) }))

import UnifiedSearch from './UnifiedSearch'

/** The page at an address, once the named requests have answered. */
function page(at: string, answers: Record<string, unknown> = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  const draw = () =>
    renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[at]}><UnifiedSearch /></MemoryRouter>
      </QueryClientProvider>,
    )
  draw()
  for (const query of qc.getQueryCache().getAll()) {
    const answer = answers[String(query.queryKey[0])]
    if (answer) qc.setQueryData(query.queryKey, answer)
  }
  const html = draw()
  const tabs = /data-testid="search-result-tabs"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
  return { html, chips: [...tabs.matchAll(/<button[^>]*>([\s\S]*?)<\/button>/g)].map((m) => m[1].split(/<[^>]*>/).join(' ').trim()) }
}

const list = (kind: string, total: number) => ({
  query: 'park', total_results: total, type_totals: { [kind]: total }, filters: { types: [kind] },
  results: total ? { [kind]: [{ result_type: 'jurisdiction', title: 'Testville, Alabama', subtitle: 'City', description: '', url: '/jurisdiction/testville_0100001', metadata: {} }] } : {},
  pagination: { page: 1, limit: 20, offset: 0, total_pages: Math.ceil(total / 20), has_next: total > 20, has_prev: false },
})

describe('a kind picked in the header or in a link', () => {
  it('stands open while everything loads, with no number yet', () => {
    const { html, chips } = page('/search?q=park&tab=jurisdictions')
    expect(chips).toEqual(['All', 'Towns and places'])
    expect(html).toMatch(/aria-current="page"[^>]*>Towns and places/)
    expect(html).toContain('aria-busy="true"')
    expect(html).not.toContain('0 places')
  })
  it('shows its list and that list’s own total before the other kinds are counted', () => {
    const { html } = page('/search?q=park&tab=jurisdictions', { 'unified-search': list('jurisdictions', 45) })
    expect(html).toContain('45 places')
    expect(html).toContain('Showing 1–20 of 45')
    expect(html).toContain('Testville')
    expect(html).not.toContain('aria-busy="true"')
  })
  it('does not say nothing was found while the other kinds are still being counted', () => {
    const { html } = page('/search?q=park&tab=jurisdictions', { 'unified-search': list('jurisdictions', 0) })
    expect(html).not.toContain('data-testid="nothing-found"')
    expect(html).not.toContain('0 places')
    expect(html).toContain('aria-busy="true"')
  })
  it('keeps every kind in place while another list loads, so the one pressed keeps the focus', () => {
    const counts = { ...list('meetings', 0), total_results: 85, type_totals: { meetings: 40, jurisdictions: 45 } }
    const { html, chips } = page('/search?q=park&tab=meetings', { 'search-tab-counts': counts })
    expect(chips[0]).toBe('All')
    expect(chips.map((c) => c.replace(/\s+/g, ' '))).toEqual(expect.arrayContaining(['Towns and places 45', 'Meetings 40']))
    expect(html).toContain('40 meetings')
    expect(html).not.toContain('Showing 1')
    expect(html).toContain('aria-busy="true"')
  })
  it('gives the All view a heading for a screen reader, since its cards are h3s under the page’s h1', () => {
    const counts = { ...list('meetings', 0), total_results: 85, type_totals: { meetings: 40, jurisdictions: 45 } }
    expect(page('/search?q=park', { 'search-tab-counts': counts }).html).toMatch(/<h2 class="sr-only">Results/)
  })
  it('leaves the Local laws list as it was: no results heading or sort of its own', () => {
    const { html } = page('/search?type=ordinance&tab=legislation')
    expect(html).not.toMatch(/<h2[^>]*>Results/)
    expect(html).not.toContain('aria-label="Sort results"')
  })
})

// @vitest-environment node
// #5277, #5385: search is the last section of home; /search stays a page of its own. Places here are test fixtures.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have.
vi.mock('../DocumentViewer', () => ({ default: () => null }))

import UnifiedSearch from '../../pages/UnifiedSearch'
import {
  asksForSearch, jumpToSection, sectionSearchHref, TOWN_LEFT_OUT, type SearchPlace,
} from '../../utils/searchSection'
import { scrollPlan } from '../../utils/scrollMemory'
import SearchSection from './SearchSection'

const town: SearchPlace = { stateCode: 'AL', city: 'Testville', label: 'Testville, Alabama' }

function draw(node: React.ReactNode, at: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, keys: qc.getQueryCache().getAll().map((q) => q.queryKey) }
}

describe('the search section', () => {
  it('has the #search anchor and names its scope, and asks for nothing before the reader is near', () => {
    for (const at of ['/', '/?state=AL']) {
      const { html, keys } = draw(<SearchSection />, at)
      expect(html).toContain('id="search"')
      expect(html).toContain('Open search')
      expect(keys).toEqual([])
    }
    expect(draw(<SearchSection />, '/?state=AL&city=Testville').html).toContain('Search · Testville, Alabama')
    expect(draw(<SearchSection place={town} />, '/').html).toContain('Testville, Alabama')
  })

  it('knows a search in the address from a place alone', () => {
    expect(asksForSearch('?state=AL&city=Testville')).toBe(false)
    expect(asksForSearch('?q=zoning')).toBe(true)
    expect(asksForSearch('?types=meetings')).toBe(true)
  })
})

describe('a town’s search is held to the town (CLAUDE.md, scope label rule)', () => {
  it('says so, and searches that town whatever the address says', () => {
    const { html, keys } = draw(<UnifiedSearch section={{ place: town, quiet: true }} />, '/jurisdiction/testville_0100001?q=zoning&state=GA&city=Atlanta')
    expect(html).toContain('Search · Testville, Alabama')
    expect(html).toContain('data-testid="search-town-note"')
    expect(html).toContain('Search all of Alabama')
    const counts = keys.find((k) => k[0] === 'search-tab-counts')!
    expect(counts.slice(3, 5)).toEqual(['AL', 'Testville'])
    const types = String(counts[2]).split(',')
    expect(types).toContain('meetings')
    for (const left of TOWN_LEFT_OUT) expect(types).not.toContain(left)
    // Kinds named in the address can't bring a left-out one back.
    const asked = draw(<UnifiedSearch section={{ place: town, quiet: true }} />, '/x?q=zoning&types=bills,meetings').keys.find((k) => k[0] === 'search-tab-counts')!
    expect(asked[2]).toBe('meetings')
  })
})

describe('sectionSearchHref', () => {
  it('stays on home, keeping its address, and fills the box with a term', () => {
    expect(sectionSearchHref('/', '?state=AL&page=3&tab=news', '?state=GA', 'guns')).toBe('/?state=AL&q=guns#search')
    expect(sectionSearchHref('/', '?map_state=GA', '')).toBe('/?map_state=GA#search')
  })

  it('opens home’s section from anywhere else, with the header’s place', () => {
    expect(sectionSearchHref('/jurisdiction/a_1/meetings', '?x=1', '?state=AL&city=Testville')).toBe(
      '/?state=AL&city=Testville#search',
    )
    expect(sectionSearchHref('/search', '?q=zoning', '')).toBe('/#search')
  })
})

describe('the Search page (#5385)', () => {
  it('keeps its own heading, browse lists and address: only home’s section changed', () => {
    const { html } = draw(<UnifiedSearch />, '/search?state=AL')
    expect(html).toContain('<h1')
    expect(html).toContain('data-testid="search-browse"')
    expect(html).not.toContain('search-town-note')
  })
})

describe('Back after searching (#5277)', () => {
  it('puts the reader back where they were on the page, and forward into the search again (#5496)', () => {
    const home = { previousPath: '/', pathname: '/', returning: true }
    // Back removes `#search`: the place they searched from, or the top if they had not scrolled.
    expect(scrollPlan({ ...home, hash: '', saved: 1200 })).toEqual({ restore: 1200 })
    expect(scrollPlan({ ...home, hash: '', saved: null })).toBe('top')
    // Forward to the search again, or Back to it from a result: where they were in it.
    expect(scrollPlan({ ...home, hash: '#search', saved: 5400 })).toEqual({ restore: 5400 })
    expect(scrollPlan({ ...home, previousPath: '/meetings/1', hash: '#search', saved: 5400 })).toEqual({ restore: 5400 })
    // The search itself (a link, not Back) is the section's own glide.
    expect(scrollPlan({ ...home, returning: false, hash: '#search', saved: null })).toBe('keep')
  })

  it('stops the glide from pulling the reader back', () => {
    vi.useFakeTimers()
    const page = Object.assign(new EventTarget(), {
      scrollY: 0, setInterval, clearInterval,
      getComputedStyle: () => ({ scrollMarginTop: '0px' }), matchMedia: () => ({ matches: false }),
    })
    vi.stubGlobal('window', page)
    let top = 4000
    const scrollIntoView = vi.fn()
    const el = { isConnected: true, scrollIntoView, getBoundingClientRect: () => ({ top }) } as unknown as HTMLElement
    jumpToSection(el)
    top = 4200
    vi.advanceTimersByTime(200)
    expect(scrollIntoView).toHaveBeenCalledTimes(2)
    page.dispatchEvent(new Event('popstate'))
    top = 4400
    vi.advanceTimersByTime(2000)
    expect(scrollIntoView).toHaveBeenCalledTimes(2)
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })
})

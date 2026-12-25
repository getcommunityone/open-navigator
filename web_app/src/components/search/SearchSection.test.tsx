// @vitest-environment node
// #5277: search is a section of the National page and of a town's front page. Places here are test fixtures.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have.
vi.mock('../DocumentViewer', () => ({ default: () => null }))

import UnifiedSearch from '../../pages/UnifiedSearch'
import {
  asksForSearch, jumpToSection, keepsScroll, sectionSearchHref, TOWN_LEFT_OUT, townSearchPlace, type SearchPlace,
} from '../../utils/searchSection'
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
    for (const at of ['/stories', '/stories?state=AL']) {
      const { html, keys } = draw(<SearchSection />, at)
      expect(html).toContain('id="search"')
      expect(html).toContain('Open search')
      expect(keys).toEqual([])
    }
    expect(draw(<SearchSection />, '/stories?state=AL&city=Testville').html).toContain('Search · Testville, Alabama')
    expect(draw(<SearchSection place={town} />, '/jurisdiction/testville_0100001').html).toContain('Testville, Alabama')
  })

  it('knows a search in the address from a place alone', () => {
    expect(asksForSearch('?state=AL&city=Testville')).toBe(false)
    expect(asksForSearch('?q=zoning')).toBe(true)
    expect(asksForSearch('?types=meetings')).toBe(true)
  })
})

describe('a town page’s search is held to the town (CLAUDE.md, scope label rule)', () => {
  it('says so, and searches that town whatever the address says', () => {
    const { html, keys } = draw(<UnifiedSearch place={town} />, '/jurisdiction/testville_0100001?q=zoning&state=GA&city=Atlanta')
    expect(html).toContain('Search · Testville, Alabama')
    expect(html).toContain('data-testid="search-town-note"')
    expect(html).toContain('Search all of Alabama')
    const counts = keys.find((k) => k[0] === 'search-tab-counts')!
    expect(counts.slice(3, 5)).toEqual(['AL', 'Testville'])
    const types = String(counts[2]).split(',')
    expect(types).toContain('meetings')
    for (const left of TOWN_LEFT_OUT) expect(types).not.toContain(left)
    // Kinds named in the address can't bring a left-out one back.
    const asked = draw(<UnifiedSearch place={town} />, '/x?q=zoning&types=bills,meetings').keys.find((k) => k[0] === 'search-tab-counts')!
    expect(asked[2]).toBe('meetings')
  })
})

describe('sectionSearchHref', () => {
  it('stays on a page with a section, keeping its address, and fills the box with a term', () => {
    expect(sectionSearchHref('/stories', '?state=AL&page=3&tab=news', '?state=GA', 'guns')).toBe('/stories?state=AL&q=guns#search')
    expect(sectionSearchHref('/jurisdiction/a_1', '', '?state=GA')).toBe('/jurisdiction/a_1#search')
  })

  it('opens home’s section from anywhere else, with the header’s place', () => {
    expect(sectionSearchHref('/jurisdiction/a_1/meetings', '?x=1', '?state=AL&city=Testville')).toBe(
      '/?state=AL&city=Testville#search',
    )
    expect(sectionSearchHref('/about', '?map_state=GA', '')).toBe('/#search')
    expect(sectionSearchHref('/', '?map_state=GA', '')).toBe('/?map_state=GA#search')
  })
})

describe('a county or district page (scope label rule)', () => {
  const county = townSearchPlace({ jurisdiction_type: 'county', name: 'Test County', state_code: 'AL', state: 'Alabama' })

  it('searches the state, which the API can do, and says it is not narrowed to the county', () => {
    expect(county).toEqual({ stateCode: 'AL', city: null, label: 'Alabama', notNarrowedTo: 'Test County' })
    const { html, keys } = draw(<UnifiedSearch place={county} />, '/jurisdiction/test_01125?q=budget')
    expect(html).toContain('Search · Alabama')
    expect(html).toContain('can’t yet be narrowed to Test County, so this searches all of Alabama')
    expect(html).not.toContain('Only records from')
    expect(keys.find((k) => k[0] === 'search-tab-counts')!.slice(3, 5)).toEqual(['AL', ''])
    const district = townSearchPlace({ jurisdiction_type: 'school_district', name: 'Test Schools', state_code: 'AL' })
    expect(district).toMatchObject({ city: null, notNarrowedTo: 'Test Schools' })
  })

  it('narrows to a city or town, and a state page to its state', () => {
    expect(townSearchPlace({ jurisdiction_type: 'town', name: 'Testville', state_code: 'AL', state: 'Alabama' }))
      .toEqual({ stateCode: 'AL', city: 'Testville', label: 'Testville, Alabama' })
    expect(townSearchPlace({ jurisdiction_type: 'state', name: 'Alabama', state_code: 'AL', state: 'Alabama' }))
      .toMatchObject({ city: null, label: 'Alabama', notNarrowedTo: undefined })
  })
})

describe('the browse tiles, which count whole states (scope label rule)', () => {
  it('are left out of a town page’s search', () => {
    expect(draw(<UnifiedSearch place={town} />, '/jurisdiction/testville_0100001').html).not.toContain('data-testid="search-browse"')
    expect(draw(<UnifiedSearch />, '/stories?state=AL').html).toContain('data-testid="search-browse"')
  })

  it('say they are statewide when the National page’s search is on a city', () => {
    expect(draw(<UnifiedSearch />, '/stories?state=AL&city=Testville').html).toContain('are for all of Alabama')
    expect(draw(<UnifiedSearch />, '/stories?state=AL').html).not.toContain('are for all of')
  })
})

describe('Back after searching (#5277)', () => {
  it('leaves the scroll to the browser within a page that ends with search', () => {
    expect(keepsScroll('/jurisdiction/a_1', '/jurisdiction/a_1', 'POP')).toBe(true)
    expect(keepsScroll('/jurisdiction/a_1', '/jurisdiction/a_1', 'PUSH')).toBe(false)
    expect(keepsScroll('/meetings/1', '/jurisdiction/a_1', 'POP')).toBe(false)
    expect(keepsScroll('/about', '/about', 'POP')).toBe(false)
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

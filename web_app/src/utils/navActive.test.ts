import { describe, expect, it } from 'vitest'
import { activeNavKey, isDataExplorerPath, searchFiltersTarget } from './navActive'

describe('activeNavKey', () => {
  it('lights only search on home: the other links open their own pages (#4138)', () => {
    expect(activeNavKey('/', 'search')).toBe('search')
    for (const id of ['data-stories', 'places', 'how-it-works', 'impact', '']) expect(activeNavKey('/', id)).toBe('home')
  })
  it('lights Data Stories on the hub and every story', () => {
    expect(activeNavKey('/stories')).toBe('stories')
    expect(activeNavKey('/stories/')).toBe('stories')
    expect(activeNavKey('/stories/data-centers')).toBe('stories')
    expect(activeNavKey('/challenge/data-centers')).toBe('stories')
    expect(activeNavKey('/stories-old')).toBeNull()
  })
  it("lights Your town on a town's pages, its newsletter and the picker (#4138)", () => {
    expect(activeNavKey('/your-town')).toBe('places')
    expect(activeNavKey('/jurisdiction/0177256')).toBe('places')
    expect(activeNavKey('/jurisdiction/0177256/meetings')).toBe('places')
    expect(activeNavKey('/this-week/0177256/2026-12-07')).toBe('places')
    expect(activeNavKey('/jurisdictions')).toBeNull()
  })
  it('lights How it works on the list and every guide (#4138)', () => {
    expect(activeNavKey('/how-it-works')).toBe('how')
    expect(activeNavKey('/how-it-works/search')).toBe('how')
  })
  it('lights Search on /search only, and ignores the home section off home', () => {
    expect(activeNavKey('/search')).toBe('search')
    expect(activeNavKey('/search', 'how-it-works')).toBe('search')
    expect(activeNavKey('/chat', 'search')).toBeNull()
  })
})

describe('isDataExplorerPath (#672)', () => {
  it('matches /data-explorer and subpaths without matching sibling prefixes', () => {
    expect(isDataExplorerPath('/data-explorer')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/map/us/2024/median_household_income')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/scorecard')).toBe(true)
    expect(isDataExplorerPath('/data-explorer-legacy')).toBe(false)
    expect(isDataExplorerPath('/stories/data-centers')).toBe(false)
    expect(isDataExplorerPath('/')).toBe(false)
  })
})

describe('searchFiltersTarget (#1543)', () => {
  it('preserves live /search query, scope, and fromHome when router location is still transitioning from Home', () => {
    expect(
      searchFiltersTarget(
        '/',
        '?state=AL&city=Tuscaloosa',
        { staleHomeState: true },
        '?state=AL&city=Tuscaloosa',
        '/search',
        '?q=data+centers&state=AL&city=Tuscaloosa',
        { fromHome: true },
      ),
    ).toEqual({
      to: { pathname: '/search', search: '?q=data+centers&state=AL&city=Tuscaloosa' },
      replace: true,
      state: { fromHome: true, openSearchFilters: true },
    })
  })

  it('does not leak departing non-home router state during transition into /search/', () => {
    expect(
      searchFiltersTarget(
        '/stories/data-centers',
        '?state=AL&city=Tuscaloosa',
        { storyOnly: 1 },
        '?state=AL&city=Tuscaloosa',
        '/search/',
        '?q=zoning&state=AL',
      ),
    ).toEqual({
      to: { pathname: '/search', search: '?q=zoning&state=AL' },
      replace: true,
      state: { openSearchFilters: true },
    })
  })

  it('preserves existing router state and active Search params when already on /search or /search/', () => {
    expect(
      searchFiltersTarget(
        '/search/',
        '?q=data+centers&state=AL&city=Tuscaloosa&tab=meetings',
        { fromHome: true },
        '?state=AL&city=Tuscaloosa',
        '/search/',
        '?q=data+centers&state=AL&city=Tuscaloosa&tab=meetings',
      ),
    ).toEqual({
      to: { pathname: '/search', search: '?q=data+centers&state=AL&city=Tuscaloosa&tab=meetings' },
      replace: true,
      state: { fromHome: true, openSearchFilters: true },
    })
  })

  it('falls back to routerSearch when router is on /search under a non-browser router', () => {
    expect(
      searchFiltersTarget('/search', '?q=zoning&state=VA', null, '?state=VA', '/', ''),
    ).toEqual({
      to: { pathname: '/search', search: '?q=zoning&state=VA' },
      replace: true,
      state: { openSearchFilters: true },
    })
  })

  it('carries only the place when opening filters from Home or a story', () => {
    expect(
      searchFiltersTarget('/', '?state=AL&city=Tuscaloosa', null, '?state=AL&city=Tuscaloosa', '/', '?state=AL&city=Tuscaloosa'),
    ).toEqual({
      to: { pathname: '/search', search: '?state=AL&city=Tuscaloosa' },
      replace: false,
      state: { fromHome: true, openSearchFilters: true },
    })
    expect(
      searchFiltersTarget(
        '/stories/data-centers',
        '?state=AL&city=Tuscaloosa',
        null,
        '?state=AL&city=Tuscaloosa',
        '/stories/data-centers',
        '?state=AL&city=Tuscaloosa',
      ),
    ).toEqual({
      to: { pathname: '/search', search: '?state=AL&city=Tuscaloosa' },
      replace: false,
      state: { fromHome: false, openSearchFilters: true },
    })
  })
})

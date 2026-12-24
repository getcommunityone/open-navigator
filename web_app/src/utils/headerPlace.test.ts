import { describe, expect, it } from 'vitest'
import { carriedPlace, headerPlace, headerPlaceLabel, headerPlaceState, pagePlaceOf, isScopeAwarePath, placePickRemounts, searchAfterPick, searchForNational, newsletterArchiveHref, thisWeekHref, searchStartQuery } from './headerPlace'

const sp = (s: string) => new URLSearchParams(s)

describe('placePickRemounts', () => {
  it('keeps home mounted so the hero can fly, and remounts every other page', () => {
    expect(placePickRemounts('/')).toBe(false)
    expect(placePickRemounts('')).toBe(false)
    expect(placePickRemounts('/stories/data-centers')).toBe(true)
    expect(placePickRemounts('/search')).toBe(true)
  })
})

describe('headerPlace', () => {
  it('prefers the place in the URL', () => {
    expect(headerPlace(sp('state=al&city=Tuscaloosa'), { state: 'MA', city: 'Boston' })).toEqual({ stateCode: 'AL', city: 'Tuscaloosa' })
  })
  it('falls back to the saved location, and to none', () => {
    expect(headerPlace(sp('q=x'), { state: 'MA', city: 'Boston' })).toEqual({ stateCode: 'MA', city: 'Boston' })
    expect(headerPlace(sp('state=ZZ'), null)).toBeNull()
    expect(headerPlace(sp(''), { state: '', city: '' })).toBeNull()
  })
  it('labels city and state, or the state alone', () => {
    expect(headerPlaceLabel({ stateCode: 'AL', city: 'Tuscaloosa' })).toBe('Tuscaloosa, AL')
    expect(headerPlaceLabel({ stateCode: 'AL', city: null })).toBe('AL')
    expect(headerPlaceLabel(null)).toBeNull()
  })
})

describe('searchAfterPick', () => {
  it('writes the pick into the URL off home, keeping other params and resetting the page', () => {
    expect(searchAfterPick('/search', sp('q=fluoride&page=3&state=MA'), { state: 'AL', city: 'Tuscaloosa' }).toString()).toBe(
      'q=fluoride&state=AL&city=Tuscaloosa',
    )
    expect(searchAfterPick('/search', sp('city=Boston'), { state: 'AL', city: '' }).toString()).toBe('state=AL')
  })
  it('clears the carried place on home', () => {
    expect(searchAfterPick('/', sp('state=MA&city=Boston'), { state: 'AL', city: 'Tuscaloosa' }).toString()).toBe('')
  })
})

describe('headerPlaceState (#1205)', () => {
  const saved = { state: 'AL', city: 'Tuscaloosa' }
  it('names the URL place on a scope-aware page', () => {
    expect(headerPlaceState('/stories/guns', sp('state=AL&city=Tuscaloosa'), { state: 'MA', city: 'Boston' })).toEqual({
      kind: 'scoped',
      place: { stateCode: 'AL', city: 'Tuscaloosa' },
    })
  })
  it('says National and offers the saved town when the page has no place', () => {
    expect(headerPlaceState('/stories/guns', sp(''), saved)).toEqual({ kind: 'national-saved', saved: { stateCode: 'AL', city: 'Tuscaloosa' } })
    expect(headerPlaceState('/search', sp('q=fluoride'), saved).kind).toBe('national-saved')
  })
  it('says National with no saved town', () => {
    expect(headerPlaceState('/jurisdictions', sp(''), null)).toEqual({ kind: 'national' })
  })
  it('keeps the town label on home and on pages that are not scope-aware', () => {
    expect(headerPlaceState('/', sp(''), saved)).toEqual({ kind: 'town', place: { stateCode: 'AL', city: 'Tuscaloosa' } })
    expect(headerPlaceState('/settings', sp(''), null)).toEqual({ kind: 'town', place: null })
    expect(headerPlaceState('/jurisdiction/0177256/meetings', sp(''), saved).kind).toBe('town')
  })
  it('matches scope-aware routes exactly', () => {
    expect(isScopeAwarePath('/stories')).toBe(true)
    expect(isScopeAwarePath('/stories/')).toBe(true)
    expect(isScopeAwarePath('/stories-old')).toBe(false)
    expect(isScopeAwarePath('/browse-topics')).toBe(true)
    expect(isScopeAwarePath('/profile')).toBe(false)
  })
})

describe('National in one click (#1285)', () => {
  it('home adds scope=national and keeps the place; the header then says National with the place offered back', async () => {
    const { searchForNational } = await import('./headerPlace')
    expect(searchForNational('/', sp('state=AL&city=Tuscaloosa'), true)?.toString()).toBe('state=AL&city=Tuscaloosa&scope=national')
    expect(searchForNational('/', sp(''), false)).toBeNull()
    expect(headerPlaceState('/', sp('scope=national'), { state: 'AL', city: 'Tuscaloosa' })).toEqual({
      kind: 'national-saved',
      saved: { stateCode: 'AL', city: 'Tuscaloosa' },
    })
  })
  it('a scoped page drops the place', async () => {
    const { searchForNational } = await import('./headerPlace')
    expect(searchForNational('/stories/data-centers', sp('state=AL&city=Tuscaloosa&screen=overview'), true)?.toString()).toBe('screen=overview')
    expect(searchForNational('/stories/data-centers', sp('screen=overview'), true)).toBeNull()
  })
  it('a pick clears scope=national', () => {
    expect(searchAfterPick('/', sp('scope=national'), { state: 'AL', city: 'Tuscaloosa' }).toString()).toBe('')
  })
})

describe('a place change on a story starts it over (#1463)', () => {
  it('sets ?screen=overview on National and a pick', () => {
    expect(searchForNational('/stories/data-centers', sp('state=AL&screen=sites'), true)?.toString()).toBe('screen=overview')
    expect(searchAfterPick('/stories/data-centers', sp('state=AL&screen=sites'), { state: 'MA', city: 'Boston' }).toString()).toBe('screen=overview&state=MA&city=Boston')
  })
  it('keeps ?screen= elsewhere', () => {
    expect(searchForNational('/search', sp('state=AL&screen=x'), true)?.toString()).toBe('screen=x')
  })
})

describe('thisWeekHref (#3514)', () => {
  it('links the named town to its weekly edition', () => {
    expect(thisWeekHref({ kind: 'scoped', place: { stateCode: 'AL', city: 'Tuscaloosa' } })).toBe('/this-week?state=AL&city=Tuscaloosa')
    expect(thisWeekHref({ kind: 'national-saved', saved: { stateCode: 'MA', city: 'Sherborn' } })).toBe('/this-week?state=MA&city=Sherborn')
  })
  it('has no link without a town', () => {
    expect(thisWeekHref({ kind: 'national' })).toBeNull()
    expect(thisWeekHref({ kind: 'town', place: null })).toBeNull()
    expect(thisWeekHref({ kind: 'scoped', place: { stateCode: 'AL', city: null } })).toBeNull()
  })
})

describe('newsletterArchiveHref (#4130)', () => {
  it("opens the place's past newsletters, or asks for a place", () => {
    expect(newsletterArchiveHref({ kind: 'scoped', place: { stateCode: 'AL', city: 'Tuscaloosa' } })).toBe('/this-week?state=AL&city=Tuscaloosa&view=archive')
    expect(newsletterArchiveHref({ kind: 'scoped', place: { stateCode: 'AL', city: '' } })).toBe('/this-week?view=archive')
  })
})

describe('where the header’s Search starts (#4267)', () => {
  const saved = { state: 'AL', city: 'Tuscaloosa' }
  const start = (path: string, search = '') => searchStartQuery(headerPlaceState(path, new URLSearchParams(search), saved))

  it('starts in the town the header names', () => {
    expect(start('/')).toBe('?state=AL&city=Tuscaloosa')
    expect(start('/stories', 'state=GA')).toBe('?state=GA')
  })

  it('starts nationwide where the header says National', () => {
    expect(start('/stories')).toBe('')
    expect(start('/', 'scope=national')).toBe('')
  })

  it("starts on the topic of a topic's page, with its place (#5252)", () => {
    const state = headerPlaceState('/stories/homelessness-and-shelters', new URLSearchParams('state=AL&city=Tuscaloosa'), null)
    expect(searchStartQuery(state, 100018)).toBe('?topic_id=100018&state=AL&city=Tuscaloosa')
    expect(searchStartQuery({ kind: 'national' }, 100018)).toBe('?topic_id=100018')
  })

  it('starts on the town of a town page (#5252)', () => {
    const page = headerPlaceState('/jurisdiction/testville_1', new URLSearchParams(), saved, { stateCode: 'GA', city: 'Testville' })
    expect(searchStartQuery(page)).toBe('?state=GA&city=Testville')
  })
})

describe('a page about one place names it (release review 2026-12-18)', () => {
  const sp = (q: string) => new URLSearchParams(q)
  const tuscaloosa = { stateCode: 'AL', city: 'Tuscaloosa' }
  it('a town page names its town, with nothing saved', () => {
    const s = headerPlaceState('/jurisdiction/tuscaloosa_0177256', sp(''), null, tuscaloosa)
    expect(s).toEqual({ kind: 'scoped', place: tuscaloosa })
    expect(headerPlaceLabel(s.kind === 'scoped' ? s.place : null)).toBe('Tuscaloosa, AL')
  })
  it('the page\'s town wins over a different saved town', () => {
    expect(headerPlaceState('/this-week/tuscaloosa_0177256', sp(''), { state: 'MA', city: 'Boston' }, tuscaloosa)).toEqual({ kind: 'scoped', place: tuscaloosa })
  })
  it('without a page place nothing changes', () => {
    expect(headerPlaceState('/jurisdiction/tuscaloosa_0177256', sp(''), null)).toEqual({ kind: 'town', place: null })
    expect(headerPlaceState('/jurisdiction/tuscaloosa_0177256', sp(''), { state: 'MA', city: 'Boston' }, null)).toEqual({
      kind: 'town',
      place: { stateCode: 'MA', city: 'Boston' },
    })
  })
  it('reads the place from the town lookup; a state names no city, and no valid state is no place', () => {
    expect(pagePlaceOf({ state_code: 'al', name: 'Tuscaloosa', jurisdiction_type: 'city' })).toEqual(tuscaloosa)
    expect(pagePlaceOf({ state_code: 'AL', name: 'Alabama', jurisdiction_type: 'state' })).toEqual({ stateCode: 'AL', city: null })
    expect(pagePlaceOf({ state_code: null, name: 'Nowhere' })).toBeNull()
    expect(pagePlaceOf(undefined)).toBeNull()
  })

  it('carries a town page place onto navigation links when the URL has no state query (#5166)', () => {
    expect(carriedPlace('/jurisdiction/tuscaloosa_0177256', sp(''), tuscaloosa)).toEqual({ state: 'AL', city: 'Tuscaloosa' })
    expect(carriedPlace('/this-week/tuscaloosa_0177256', sp(''), tuscaloosa)).toEqual({ state: 'AL', city: 'Tuscaloosa' })
    expect(carriedPlace('/jurisdiction/tuscaloosa_0177256', sp('state=GA&city=Atlanta'), tuscaloosa)).toEqual({ state: 'GA', city: 'Atlanta' })
    expect(carriedPlace('/how-it-works', sp(''), null)).toBeNull()
  })
})

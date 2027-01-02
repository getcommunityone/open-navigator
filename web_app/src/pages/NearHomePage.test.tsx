// #4216: what is near my home. Test-only responses: nothing here is served.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import NearHomePage, { NearHomeResult, UNMATCHED_POINT, UNMATCHED_ZIP } from './NearHomePage'
import { directionsUrl, distanceLabel, noneLine, phoneHref, type NearHome, type NearItem } from '../utils/nearHome'

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, user: null }) }))

const item = (over: Partial<NearItem>): NearItem => ({
  kind: 'food', id: 'f1', name: 'Test Pantry', detail: '1 Main St, Testville, ZZ', phone: '(205) 555-0100', day: null,
  distance_miles: 0.4, location_is_approximate: false, source_url: 'https://example.org', ...over,
})
const answer = (over: Partial<NearHome>): NearHome => ({
  matched: true, scope: 'mile', radius_miles: 1, block_group_geoid: '990010001001', block_geoid: '990010070021053', tract_geoid: '99001007002',
  governing: { jurisdiction_id: 'testville_1', name: 'Testville', geoid: '9900100' }, county: null,
  counts: { decision: 12, food: 1, shelter: 0, health: 0, jobs: 0, data_center: 0 },
  items: [item({ kind: 'decision', id: 'd 1', name: 'Rezoning approved', detail: 'Testville · Approved', phone: null, day: '2026-01-02', source_url: null }), item({})],
  unavailable: [], left_out: 'Meetings are left out.', ...over,
})
const html = (el: JSX.Element) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{el}</MemoryRouter>
    </QueryClientProvider>,
  )

describe('NearHomePage', () => {
  it('asks first for an address or the nearest intersection, then offers the location and the ZIP code (#6107)', () => {
    const out = html(<NearHomePage />)
    expect(out).toContain('Your address, or the nearest intersection')
    expect(out.indexOf('for="near-home-place"')).toBeLessThan(out.indexOf('Use my location'))
    expect(out.indexOf('Use my location')).toBeLessThan(out.indexOf('for="near-home-zip"'))
    expect(out).toContain('aria-describedby="near-home-hint near-home-privacy"')
    expect(out).toContain('What you type, or your location, goes to the U.S. Census Bureau for this one answer. We don’t store it.')
    expect(out).toContain('href="/who-governs"')
  })

  it('never puts the location or the ZIP in a URL, analytics or storage', () => {
    const src = readFileSync(new URL('./NearHomePage.tsx', import.meta.url), 'utf8')
    expect(src).toContain("api.post<NearHome>('/near-home', asked.where)")
    expect(src).toContain("api.post<NearHome>('/near-home', { ...state.where, radius_miles: reach })")
    expect(src).toContain("api.post<FoundPlace>('/near-home/find', { place: place.trim() })")
    expect(src).not.toMatch(/localStorage|sessionStorage|useSearchParams|navigate\(|track\([^)]*(zip|point|where|place)/)
  })

  it('says the answer is about the block the reader chose on the map (#5965)', () => {
    expect(html(<NearHomeResult data={answer({})} picked />)).toContain('Within a mile of your block')
    expect(html(<NearHomeResult data={answer({})} picked home />)).toContain('Within a mile of your home')
    expect(html(<NearHomeResult data={answer({})} />)).not.toContain('Within a mile of your block')
  })

  it('calls the block by its streets, before its numbers (#6098)', () => {
    const out = html(<NearHomeResult data={answer({ area_name: 'the Census block bounded by Oak St and Elm St (ZIP 99999)' })} />)
    expect(out).toContain('You are in the Census block bounded by Oak St and Elm St (ZIP 99999).')
    expect(html(<NearHomeResult data={answer({ area_name: 'Census tract 1.02 (ZIP 99999)' })} picked blockName="the Census block bounded by Oak St and Elm St" />)).toContain(
      'You are in the Census block bounded by Oak St and Elm St (ZIP 99999).',
    )
  })

  it('says which block the answer is about, by its streets, before its numbers (#6107)', () => {
    const out = html(<NearHomeResult data={answer({})} picked blockName="the Census block bounded by Oak St and Elm St" />)
    expect(out).toContain('You are in the Census block bounded by Oak St and Elm St.')
    expect(out.indexOf('You are in')).toBeLessThan(out.indexOf('Your census tract is'))
    expect(html(<NearHomeResult data={answer({})} />)).not.toContain('You are in')
  })

  it('says a home’s location is approximate instead of giving a distance (#5560)', () => {
    const home = item({ kind: 'decision', id: 'd2', name: 'Variance approved', phone: null, day: '2026-01-02', distance_miles: null, location_is_approximate: true })
    const out = html(<NearHomeResult data={answer({ items: [home] })} />)
    expect(out).toContain('Jan 2, 2026 · Approximate location')
    expect(out).not.toMatch(/miles away|Very close/)
  })

  it('lists what is near, with distance, the whole count and a way to act', () => {
    const out = html(<NearHomeResult data={answer({})} />)
    expect(out).toContain('Within a mile of you')
    expect(out).toContain('href="/decisions/d%201"')
    expect(out).toContain('The 1 newest of 12')
    expect(out).toContain('0.4 miles away')
    expect(out).toContain('Jan 2, 2026')
    expect(out).toContain('href="tel:+12055550100"')
    expect(out).toContain('href="/jurisdiction/testville_1/government"')
    expect(out).toContain('We have no shelters, hospitals or health centers, job centers or data centers on record within a mile.')
    expect(out).toContain('Meetings are left out.')
    expect(out).not.toContain('990010001001')
  })

  it('tells the reader their census tract and block (#5562)', () => {
    const out = html(<NearHomeResult data={answer({})} />)
    expect(out).toContain('Your census tract is 70.02, and your block is 1053.')
    expect(out).toContain('990010070021053')
    expect(out).toContain('href="/reels"')
    expect(out).toContain('Watch Reels near your block')
    expect(out).not.toContain('/reels?')
    expect(html(<NearHomeResult data={answer({ block_geoid: null, tract_geoid: null })} />)).not.toContain('census tract')
  })

  it('a ZIP answer never says within a mile', () => {
    const out = html(<NearHomeResult data={answer({ scope: 'zip', radius_miles: null, governing: null, left_out: null, counts: { food: 25, jobs: 0 }, items: [item({ distance_miles: null })] })} />)
    expect(out).toContain('In your ZIP code')
    expect(out).toContain('1 of 25')
    expect(out).not.toMatch(/within a mile|away|nearest/i)
  })

  it('a kind that could not be read is not called none', () => {
    const data = answer({ unavailable: ['health'], counts: { decision: 12, food: 1, shelter: 0 } })
    expect(html(<NearHomeResult data={data} />)).toContain('We couldn’t load hospitals or health centers just now.')
    expect(noneLine(data)).toBe('We have no shelters on record within a mile.')
  })

  it('says when a point or a ZIP is not matched', () => {
    expect(html(<NearHomeResult data={answer({ matched: false })} />)).toContain(UNMATCHED_POINT)
    expect(html(<NearHomeResult data={answer({ matched: false, scope: 'zip' })} />)).toContain(UNMATCHED_ZIP)
  })

  it('words and links', () => {
    expect([distanceLabel(0), distanceLabel(1), distanceLabel(0.3), distanceLabel(null)]).toEqual(['Very close', '1.0 mile away', '0.3 miles away', null])
    expect(directionsUrl(item({}))).toContain('destination=1%20Main%20St')
    expect(directionsUrl(item({ kind: 'decision' }))).toBeNull()
    expect([phoneHref('1-205-555-0100 ext 4'), phoneHref('555-0100'), phoneHref(null)]).toEqual(['tel:+12055550100', null, null])
  })
})

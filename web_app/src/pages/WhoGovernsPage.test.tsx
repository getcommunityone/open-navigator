// #244: the page that says who governs a home. Test-only responses: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import WhoGovernsPage, { UNMATCHED, WhoGovernsResult, ZIP_UNKNOWN, ZipResult } from './WhoGovernsPage'
import type { GoverningBodyResponse } from '../utils/governingBody'
import type { ZipLookup } from '../utils/zipLookup'

const r = (over: Partial<GoverningBodyResponse>): GoverningBodyResponse => ({
  governing: { jurisdiction_id: 'muni_1', name: 'Testville city', geoid: '0100001', state_code: 'AL' },
  county: { jurisdiction_id: 'county_01001', name: 'Test County', geoid: '01001', state_code: 'AL' },
  unincorporated: false,
  basis: 'incorporated_place',
  source: 'U.S. Census Geocoder',
  ...over,
})

const html = (el: JSX.Element) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)

describe('WhoGovernsPage', () => {
  it('asks for a ZIP code or the location, never a street address (#4340)', () => {
    const out = html(<WhoGovernsPage />)
    expect(out).toContain('Who governs where I live?')
    expect(out).toContain('for="who-governs-zip"')
    expect(out).toContain('Use my location')
    expect(out).not.toContain('Use my location instead')
    expect(out).toContain('Or enter your ZIP code')
    // The same order as What's near my home: the location button first, then the ZIP box (#4565).
    expect(out.indexOf('Use my location')).toBeLessThan(out.indexOf('<input'))
    expect(out).toContain('href="/near-home"')
    expect(out.match(/<input/g)).toHaveLength(1)
    expect(out.replace('No street address needed.', '')).not.toMatch(/address/i)
  })

  it('says where the location goes and that it is not stored (#4312)', () => {
    const out = html(<WhoGovernsPage />)
    expect(out).toContain('U.S. Census Bureau')
    expect(out).toContain('We don’t store it.')
    expect(out).toContain('aria-describedby="who-governs-privacy"')
  })

  it('shows the governing body with links to the pages we hold', () => {
    const out = html(<WhoGovernsResult data={r({})} />)
    expect(out).toContain('Testville city governs where you are')
    expect(out).toContain('href="/jurisdiction/muni_1"')
    expect(out).toContain('Test County governs county matters')
    expect(out).toContain('U.S. Census Geocoder')
  })

  it('says plainly when the point is in no area', () => {
    const out = html(<WhoGovernsResult data={r({ governing: null, county: null, basis: null, unincorporated: null })} />)
    expect(out).toContain(UNMATCHED.replace(/'/g, '&#x27;'))
    expect(out).not.toContain('governs where you are')
  })

  describe('a ZIP code', () => {
    const county = { layer: 'county', jurisdiction_id: 'test_01001', name: 'Test County', state_code: 'AL' }
    const city = { layer: 'place', jurisdiction_id: 'testville_0100001', name: 'Testville', state_code: 'AL' }
    const zip = (over: Partial<ZipLookup>): ZipLookup => ({ zip: '99999', available: true, resolved: [city, county], questions: [], special_districts: [], ...over })
    const split = zip({
      resolved: [county],
      questions: [
        {
          layer: 'place',
          choices: [
            { jurisdiction_id: 'testville_0100001', name: 'Testville', population_share: 0.8 },
            { jurisdiction_id: 'test_01001', name: 'Test County (unincorporated)', population_share: 0.2 },
            { jurisdiction_id: 'oak_0100002', name: 'Oak', label: 'Oak (town)', population_share: 0 },
          ],
        },
        { layer: 'school_district', choices: [] },
      ],
    })
    const show = (lookup: ZipLookup, picked: string | null = null) => html(<ZipResult lookup={lookup} picked={picked} onPick={() => {}} />)

    it('answers for the ZIP, and says how to be sure', () => {
      const out = show(zip({}))
      expect(out).toContain('Testville governs most of ZIP code 99999')
      expect(out).toContain('To be sure, use your location when you are at home.')
      expect(out).toContain('Test County governs county matters')
      expect(out).not.toContain('governs where you are')
    })

    it('asks only about the city limits, and gives no answer until it is picked', () => {
      const out = show(split)
      expect(out).toContain('Which city or town is your home in?')
      expect(out).not.toContain('school district')
      expect(out).toContain('Not sure which side you are on?')
      expect(out).not.toContain('data-answer')
    })

    it('outside the limits the county governs, with no second county line', () => {
      const out = show(split, 'test_01001')
      expect(out).toContain('Test County governs your home')
      expect(out).toContain('href="/jurisdiction/test_01001"')
      expect(out).not.toContain('governs county matters')
      expect(show(split, 'testville_0100001')).toContain('Testville governs your home')
      expect(show(split, 'oak_0100002')).toContain('Oak (town) governs your home')
    })

    it('says so when the ZIP is not on record', () => {
      expect(show(zip({ resolved: [] }))).toContain(ZIP_UNKNOWN.replace(/'/g, '&#x27;'))
    })
  })
})

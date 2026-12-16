// #244: the address box page. Test-only responses: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import WhoGovernsPage, { UNMATCHED, WhoGovernsResult } from './WhoGovernsPage'
import type { GoverningBodyResponse } from '../utils/governingBody'

const r = (over: Partial<GoverningBodyResponse>): GoverningBodyResponse => ({
  matched_address: '1 MAIN ST, TESTVILLE, AL, 35000',
  governing: { jurisdiction_id: 'muni_1', name: 'Testville city', geoid: '0100001', state_code: 'AL' },
  county: { jurisdiction_id: 'county_01001', name: 'Test County', geoid: '01001', state_code: 'AL' },
  unincorporated: false,
  basis: 'incorporated_place',
  source: 'U.S. Census Geocoder',
  ...over,
})

const html = (el: JSX.Element) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)

describe('WhoGovernsPage', () => {
  it('shows the address box and says the address is not kept', () => {
    const out = html(<WhoGovernsPage />)
    expect(out).toContain('Who governs my address?')
    expect(out).toContain('id="who-governs-address"')
    expect(out).toContain("don&#x27;t keep it")
  })

  it('shows the governing body with links to the pages we hold', () => {
    const out = html(<WhoGovernsResult data={r({})} />)
    expect(out).toContain('Testville city governs this address')
    expect(out).toContain('href="/jurisdiction/muni_1/meetings"')
    expect(out).toContain('Test County governs county matters')
    expect(out).toContain('Matched as: 1 MAIN ST')
    expect(out).toContain('U.S. Census Geocoder')
  })

  it('says plainly when the address is not matched', () => {
    const out = html(<WhoGovernsResult data={r({ governing: null, county: null, basis: null, unincorporated: null })} />)
    expect(out).toContain(UNMATCHED.replaceAll("'", '&#x27;'))
    expect(out).not.toContain('governs this address')
  })
})

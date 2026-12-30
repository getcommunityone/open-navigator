// #5639: a street address leaves the page once, in a request's body, and is written nowhere. Made-up address, no network.
import { readFileSync } from 'node:fs'
import { afterEach, describe, expect, it, vi } from 'vitest'

const sent: { url: string; init: RequestInit }[] = []
let answer: () => Response = () => new Response('{}')
vi.mock('../lib/api', () => ({ tracedFetch: async (url: string, init: RequestInit) => (sent.push({ url, init }), answer()) }))
const { lookUpAddress } = await import('./addressLookup')
const { ADDRESS_NOTE, addressResult } = await import('../utils/addressSearch')

const ADDRESS = '12345 Zzyzx Test Lane, Testville, ZZ 99999'
const found = { found: true, label: ADDRESS, latitude: 33, longitude: -87, state_code: 'AL', county_geoid: '01125', zip: '99999' }
afterEach(() => void (sent.length = 0))

describe('looking up an address', () => {
  it('sends it in the body, never in the web address, and asks the browser not to keep the answer', async () => {
    answer = () => Response.json(found)
    expect(await lookUpAddress(ADDRESS)).toEqual(found)
    expect(sent).toHaveLength(1)
    expect(sent[0]!.url).toBe('/api/geocode/address')
    expect(sent[0]!.init).toMatchObject({ method: 'POST', cache: 'no-store', body: JSON.stringify({ address: ADDRESS }) })
  })
  it('fails without repeating the address', async () => {
    answer = () => new Response('', { status: 503 })
    await expect(lookUpAddress(ADDRESS)).rejects.toThrow(/^address lookup$/)
  })
  it('gives the map a pin, or nothing where there is no match', () => {
    expect(addressResult(found)).toMatchObject({ granularity: 'address', shortLabel: ADDRESS, lat: 33, lon: -87, stateCode: 'AL', countyGeoid: '01125' })
    expect(addressResult({ ...found, found: false })).toBeNull()
    expect(addressResult({ ...found, latitude: null })).toBeNull()
  })
})

describe('the address stays in the page’s memory', () => {
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8')
  it('is never cached, stored, counted or put in the web address', () => {
    for (const f of ['./addressLookup.ts', '../utils/addressSearch.ts', '../components/MapPlaceSearch.tsx', '../components/stance/spot.ts', '../components/stance/SpotLayer.tsx', '../components/explorer/PinnedStreets.tsx', '../components/explorer/PinnedView.tsx', '../components/explorer/pinned.ts'])
      expect(read(f), f).not.toMatch(/localStorage|sessionStorage|document\.cookie|\btrack\(|lib\/analytics|console\.|useMutation|setSearchParams/)
    expect(read('../components/explorer/PinnedStreets.tsx').match(/queryKey: \[[^\]]*\]/g)).toEqual(["queryKey: ['us-atlas-counties-lnglat']", "queryKey: ['zcta-topo', fips]"])
  })
  it('the page writes only that there is a pin, not where', () => {
    const page = read('../pages/CensusDrilldownMapPage.tsx')
    expect(page).toContain("next.set(PIN_PARAM, '1')")
    expect(page.match(/PIN_PARAM, (?!'1'\)|'proposition')/g)).toBeNull()
    expect(page).not.toMatch(/next\.set\([^)]*(localPin|searchedPlace|r\.(lat|lon|shortLabel|displayName))/)
  })
  it('the box says who looks it up and that we don’t keep it, before it is sent', () => {
    expect(ADDRESS_NOTE).toMatch(/Census Bureau/)
    expect(ADDRESS_NOTE).toMatch(/don’t keep it/)
  })
})

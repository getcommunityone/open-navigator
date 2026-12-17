import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { GetHelpView } from './GetHelpHere'
import { faithLabel, streetOnly } from '../../api/homelessResources'
import { helpPopupHtml } from '../../lib/helpPopup'
import { DEFAULT_HELP_TAG, fetchHelpResources, helpParams, parseHelpTag, pinnable, type HelpResource } from '../../api/homelessResources'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))
// #4118: HelpMap loads leaflet, which reads `window` as the module loads. This file
// renders with renderToStaticMarkup, so that lazy import can finish where there is no
// window and fail the run after the tests have passed. The mock never loads leaflet.
vi.mock('./HelpMap', () => ({ default: () => null }))

const row = (o: Partial<HelpResource> = {}): HelpResource => ({
  resource_id: 'r1', name: 'Hope House', resource_type: 'shelter', service_tags: ['shelter'], address: '1 Main St', city: 'Tuscaloosa',
  state_code: 'AL', zip: '35401', phone: '(205) 555-0100', website_url: 'https://hope.example.org', latitude: 33.2, longitude: -87.5,
  location_withheld: false, distance_miles: null, jurisdiction_id: 'j1', source: 'hud', source_url: 'https://hud.example.gov/x',
  attribution: 'HUD Open Data', as_of: null, ...o,
})
const view = (data: Parameters<typeof GetHelpView>[0]['data'], tag: Parameters<typeof GetHelpView>[0]['tag'] = 'shelter') =>
  renderToStaticMarkup(<GetHelpView placeName="Tuscaloosa" tag={tag} onTag={() => {}} data={data} loading={false} failed={false} />)

describe('Get help here (#2314)', () => {
  it('lists each row with name, tel link, website, city, credit, and the tag it matched', async () => {
    const html = view({ available: true, total: 1, items: [row()], note: null })
    // The pin count is on the section, not the map. The map import must settle as the mock (#4118).
    const map = await import('./HelpMap')
    expect(map.default({ items: [row()], scopeLabel: 'Shelter · Tuscaloosa' })).toBeNull()
    expect(html).toContain('Hope House')
    expect(html).toContain('href="tel:2055550100"')
    expect(html).toContain('href="https://hope.example.org"')
    expect(html).toContain('Tuscaloosa')
    expect(html).toContain('href="https://hud.example.gov/x"')
    expect(html).toContain('HUD Open Data')
    expect(html).toContain('Matched: Shelter')
    expect(html).toContain('data-help-pins="1"')
  })

  it('shows a neutral faith-based label next to the name, and nothing when unknown (#2319)', () => {
    const html = view({
      available: true,
      total: 3,
      items: [
        row({ resource_id: 'a', name: 'Downtown Shelter' }),
        row({ resource_id: 'b', name: 'Catholic Charities Shelter', is_faith_based: true, faith_affiliation: 'Catholic Charities' }),
        row({ resource_id: 'c', name: 'First Church Pantry', is_faith_based: true, faith_affiliation: null }),
      ],
      note: null,
    })
    expect(html).toContain('Faith-based (Catholic Charities)')
    expect(html.match(/data-help-faith/g)).toHaveLength(2)
    // The order is the API's: never ranked by the flag.
    expect(html.indexOf('Downtown Shelter')).toBeLessThan(html.indexOf('Catholic Charities Shelter'))
    expect(faithLabel({ is_faith_based: null, faith_affiliation: null })).toBeNull()
    expect(faithLabel({ is_faith_based: true, faith_affiliation: null })).toBe('Faith-based')
  })

  it('names the place and the active tag in the title', () => {
    const html = view({ available: true, total: 1, items: [row({ service_tags: ['food_pantry'] })], note: null }, 'food_pantry')
    expect(html).toContain('Find local help · Food · Tuscaloosa')
    expect(html).toContain('Matched: Food')
  })

  it('puts the tag in the request and reads it back from the URL value', async () => {
    expect(parseHelpTag('food_pantry')).toBe('food_pantry')
    expect(parseHelpTag('nonsense')).toBe(DEFAULT_HELP_TAG)
    expect(parseHelpTag(null)).toBe('shelter')
    expect(helpParams('j1', 'pets_allowed')).toEqual({ jurisdiction_id: 'j1', tag: 'pets_allowed', limit: 200 })
    get.mockResolvedValue({ data: { available: true, total: 0, items: [], note: null } })
    await fetchHelpResources('j1', 'women')
    expect(get).toHaveBeenCalledWith('/homeless-resources', { params: { jurisdiction_id: 'j1', tag: 'women', limit: 200 } })
  })

  it('says how many are shown when the list is capped', () => {
    const html = view({ available: true, total: 450, items: [row()], note: null })
    expect(html).toContain('Showing 1 of 450')
    expect(view({ available: true, total: 1, items: [row()], note: null })).not.toContain('Showing')
  })

  it('shows the 211 line when nothing is listed, and no map', () => {
    const html = view({ available: true, total: 0, items: [], note: null })
    expect(html).toContain('No listings found here. Call 211 or visit <a')
    expect(html).toContain('href="https://211.org"')
    expect(html).not.toContain('data-help-pins')
  })

  it('says unavailable, not empty, when the table is not served', () => {
    const html = view({ available: false, total: 0, items: [], note: null })
    expect(html).toContain('data-help-unavailable')
    expect(html).not.toContain('No listings found')
  })

  it('shows a withheld row with phone and city only: no address, no pin', () => {
    const w = row({ location_withheld: true, address: '99 Secret Ln', zip: '35401', name: 'Safe Place' })
    const html = view({ available: true, total: 1, items: [w], note: null })
    expect(html).toContain('Safe Place')
    expect(html).toContain('href="tel:2055550100"')
    expect(html).toContain('Tuscaloosa')
    expect(html).not.toContain('Secret')
    expect(html).not.toContain('35401')
    expect(html).not.toContain('data-help-pins')
    expect(pinnable(w)).toBe(false)
    expect(pinnable(row())).toBe(true)
    expect(pinnable(row({ latitude: null }))).toBe(false)
  })

  it('shows where inside the building when the source gave it, and never for a withheld row (#2581)', () => {
    const html = view({ available: true, total: 1, items: [row({ address: '180 Medical Park Pl, Suite 201', where_inside: 'Suite 201' })], note: null })
    expect(html).toMatch(/data-help-inside="">Inside: <span[^>]*>Suite 201</)
    expect(html.match(/Suite 201/g)).toHaveLength(1) // shown once, not in the address too
    expect(html).toContain('180 Medical Park Pl, Tuscaloosa')
    expect(streetOnly('118 E 7TH ST STE 1A', 'STE 1A')).toBe('118 E 7TH ST')
    expect(streetOnly('1 Main St', 'Suite 9')).toBe('1 Main St')
    expect(view({ available: true, total: 1, items: [row()], note: null })).not.toContain('data-help-inside')
    const w = row({ location_withheld: true, where_inside: 'Suite 9' })
    expect(view({ available: true, total: 1, items: [w], note: null })).not.toContain('Suite 9')
  })

  it('escapes what a popup shows', () => {
    expect(helpPopupHtml(row({ name: '<b>x</b>' }))).not.toContain('<b>x')
  })

  it('each listing offers Call when it has a number, and Send to someone always (#2367)', () => {
    const html = view({ available: true, total: 2, items: [row(), row({ resource_id: 'r2', name: 'No Phone', phone: null })], note: null })
    expect(html.match(/data-help-actions=/g)?.length).toBe(2)
    expect(html.match(/data-help-call=/g)?.length).toBe(1)
    expect(html.match(/Send to someone/g)?.length).toBe(2)
  })

  it('a health center says its source date and to call to confirm hours; we never claim a booking (#2306)', () => {
    const h = row({ name: 'Mercy Clinic', service_tags: ['health_care'], resource_type: 'health_center', as_of: '2026-12-07', attribution: 'HRSA Data Warehouse' })
    const html = view({ available: true, total: 1, items: [h], note: null }, 'health_care')
    expect(html).toContain('as of Dec 7, 2026')
    expect(html).toContain('Call to confirm hours')
    expect(html.toLowerCase()).not.toContain('booked')
  })

  it('a listing without a date shows no as-of line', () => {
    const html = view({ available: true, total: 1, items: [row({ as_of: null })], note: null })
    expect(html).not.toContain('as of')
  })
})

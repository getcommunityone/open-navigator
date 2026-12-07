import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { GetHelpView } from './GetHelpHere'
import { helpPopupHtml } from '../../lib/helpPopup'
import { DEFAULT_HELP_TAG, fetchHelpResources, helpParams, parseHelpTag, pinnable, type HelpResource } from '../../api/homelessResources'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))

const row = (o: Partial<HelpResource> = {}): HelpResource => ({
  resource_id: 'r1', name: 'Hope House', resource_type: 'shelter', service_tags: ['shelter'], address: '1 Main St', city: 'Tuscaloosa',
  state_code: 'AL', zip: '35401', phone: '(205) 555-0100', website_url: 'https://hope.example.org', latitude: 33.2, longitude: -87.5,
  location_withheld: false, distance_miles: null, jurisdiction_id: 'j1', source: 'hud', source_url: 'https://hud.example.gov/x',
  attribution: 'HUD Open Data', as_of: null, ...o,
})
const view = (data: Parameters<typeof GetHelpView>[0]['data'], tag: Parameters<typeof GetHelpView>[0]['tag'] = 'shelter') =>
  renderToStaticMarkup(<GetHelpView placeName="Tuscaloosa" tag={tag} onTag={() => {}} data={data} loading={false} failed={false} />)

describe('Get help here (#2314)', () => {
  it('lists each row with name, tel link, website, city, credit, and the tag it matched', () => {
    const html = view({ available: true, total: 1, items: [row()], note: null })
    expect(html).toContain('Hope House')
    expect(html).toContain('href="tel:2055550100"')
    expect(html).toContain('href="https://hope.example.org"')
    expect(html).toContain('Tuscaloosa')
    expect(html).toContain('href="https://hud.example.gov/x"')
    expect(html).toContain('HUD Open Data')
    expect(html).toContain('Matched: Shelter')
    expect(html).toContain('data-help-pins="1"')
  })

  it('names the place and the active tag in the title', () => {
    const html = view({ available: true, total: 1, items: [row({ service_tags: ['food_pantry'] })], note: null }, 'food_pantry')
    expect(html).toContain('Get help here · Food · Tuscaloosa')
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

  it('escapes what a popup shows', () => {
    expect(helpPopupHtml(row({ name: '<b>x</b>' }))).not.toContain('<b>x')
  })

  it('each row can go to someone else as a text with the name and phone, never a withheld address (#2305)', () => {
    const w = row({ location_withheld: true, address: '99 Secret Ln', name: 'Safe Place' })
    const html = view({ available: true, total: 1, items: [w], note: null })
    expect(html).toContain('data-for-someone-else')
    const sms = html.match(/href="(sms:[^"]+)"/)?.[1] ?? ''
    expect(decodeURIComponent(sms.replace(/&amp;/g, '&'))).toContain('Safe Place')
    expect(decodeURIComponent(sms)).toContain('(205) 555-0100')
    expect(decodeURIComponent(sms)).not.toContain('Secret')
    expect(html).toContain('Call script')
  })
})

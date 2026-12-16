import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { HelpResource, HelpResources } from '../../api/homelessResources'
import { bookHealthState, milesLabel, parseZip } from '../../utils/bookHealth'
import { BookHealthView } from './BookHealthAppointment'

// Test fixture only: the response shape, never served.
const row = (id: string, distance: number | null, over: Partial<HelpResource> = {}): HelpResource => ({
  resource_id: id,
  name: `Center ${id}`,
  resource_type: 'health_center',
  service_tags: ['health_care'],
  address: '1 Test St',
  where_inside: null,
  city: 'Testville',
  state_code: 'AL',
  zip: '00000',
  phone: '555-0100',
  website_url: null,
  latitude: 1,
  longitude: 1,
  location_withheld: false,
  distance_miles: distance,
  jurisdiction_id: null,
  source: 'hrsa',
  source_url: 'https://example.org',
  attribution: 'HRSA',
  as_of: null,
  ...over,
})

const resp = (items: HelpResource[], over: Partial<HelpResources> = {}): HelpResources => ({ available: true, total: items.length, items, note: null, ...over })
const noop = () => undefined
const view = (state: Parameters<typeof BookHealthView>[0]['state'], data?: HelpResources, invalid = false) =>
  renderToStaticMarkup(<BookHealthView state={state} data={data} zipInput="" invalid={invalid} onZipInput={noop} onSubmit={noop} />)
const ready = { isPending: false, isError: false }

describe('BookHealthAppointment (#2375)', () => {
  it('takes a 5-digit ZIP, or a ZIP+4, and nothing else', () => {
    expect(parseZip(' 35401 ')).toBe('35401')
    expect(parseZip('35401-1234')).toBe('35401')
    expect(parseZip('3540')).toBeNull()
    expect(parseZip('abcde')).toBeNull()
    expect(parseZip('')).toBeNull()
  })

  it('labels distances in plain miles', () => {
    expect(milesLabel(2.44)).toBe('2.4 miles')
    expect(milesLabel(1)).toBe('1 mile')
    expect(milesLabel(12.6)).toBe('13 miles')
    expect(milesLabel(null)).toBeNull()
  })

  it('reads idle before a ZIP, then loading, error, unavailable, none and list', () => {
    expect(bookHealthState(null, { isPending: true, isError: false }, undefined)).toBe('idle')
    expect(bookHealthState('35401', { isPending: true, isError: false }, undefined)).toBe('loading')
    expect(bookHealthState('35401', { isPending: false, isError: true }, undefined)).toBe('error')
    expect(bookHealthState('35401', ready, resp([], { available: false }))).toBe('unavailable')
    expect(bookHealthState('35401', ready, resp([]))).toBe('none')
    expect(bookHealthState('35401', ready, resp([row('a', 1)]))).toBe('list')
  })

  it('shows the nearest three with distance, phone and the call and send actions', () => {
    const html = view('list', resp([row('a', 0.5), row('b', 2.44), row('c', 4), row('d', 9)]))
    expect(html.match(/data-book-health-row=/g)).toHaveLength(3)
    expect(html).toContain('0.5 miles away · 1 Test St, Testville, AL')
    expect(html).toContain('href="tel:5550100"')
    expect(html).toContain('data-help-actions=""')
    expect(html).toContain('we never book for you')
  })

  it('never shows a withheld address', () => {
    const html = view('list', resp([row('dv', 1, { location_withheld: true, address: '9 Hidden Rd' })]))
    expect(html).not.toContain('9 Hidden Rd')
  })

  it('says the ZIP is not kept, and says plainly when nothing comes back', () => {
    expect(view('idle')).toContain("We don&#x27;t keep your ZIP code.")
    expect(view('none', resp([], { note: "We don't have that ZIP code on record." }))).toContain('have that ZIP code on record')
    expect(view('unavailable', resp([], { available: false }))).toContain('isn&#x27;t available yet')
    expect(view('error')).toContain('could not be loaded')
    expect(view('idle', undefined, true)).toContain('Enter a 5-digit ZIP code.')
  })
})

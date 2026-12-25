import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { HelpResource } from '../../api/homelessResources'
import { helpCallScript } from '../../utils/helpScripts'
import { GetHelpView } from '../place/GetHelpHere'
import TopicSiteHelp, { LocalOffice } from './TopicSiteHelp'

// leaflet reads `window` as it loads, and these tests have none.
vi.mock('../place/HelpMap', () => ({ default: () => null }))

const row = (o: Partial<HelpResource>): HelpResource => ({
  resource_id: 'r1', name: 'Sample House', resource_type: 'shelter', service_tags: ['shelter'], address: '1 Sample St', city: 'Testville', state_code: 'AL', zip: '35401',
  phone: '555-0100', website_url: null, latitude: 33, longitude: -87, location_withheld: false, distance_miles: null, jurisdiction_id: 'j1', source: 's', source_url: 'https://example.org', attribution: 'Sample source', as_of: null, ...o,
})

describe('the help pages', () => {
  it('give 211 first, even before a town is chosen', () => {
    const client = new QueryClient()
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <StaticRouter location="/"><TopicSiteHelp tag="shelter" stateCode={null} city={null} /></StaticRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('href="tel:211"')
    expect(html).toContain('We don’t know which shelters have room.')
  })
  it('never show an address a shelter keeps private, even if the answer carried one', () => {
    const items = [row({ name: 'Private House', location_withheld: true, address: '99 Hidden Ln', where_inside: 'Suite 9' })]
    const html = renderToStaticMarkup(<GetHelpView placeName="Testville" tag="shelter" data={{ available: true, total: 1, items, note: null }} loading={false} failed={false} />)
    expect(html).toContain('Private House')
    expect(html).not.toContain('Hidden')
    expect(html).not.toContain('Suite 9')
    expect(html).not.toContain('data-help-pins') // no map at all: nothing here may be pinned
  })
  it('have no kind-of-help buttons on a page about one kind', () => {
    const html = renderToStaticMarkup(<GetHelpView placeName="Testville" tag="transitional_housing" data={{ available: true, total: 0, items: [], note: null }} loading={false} failed={false} />)
    expect(html).not.toContain('aria-label="Kind of help"')
    expect(html).toContain('Transitional housing')
  })
  it('suggest what to ask for the kind of help on the page', () => {
    const r = { name: 'Sample Pantry', phone: null, city: null, state_code: null, address: null, location_withheld: false, website_url: null }
    expect(helpCallScript(r, 'food_pantry')).toContain('When are you open')
    expect(helpCallScript(r, 'transitional_housing')).toContain('Are you taking applications?')
    expect(helpCallScript(r, 'shelter')).toContain('Do you have room tonight?')
  })
})

describe('the local housing office', () => {
  const office = { coc_code: 'AL-000', coc_name: 'Sample CoC', state_code: 'AL', contact_phone: '555-0100', contact_phone_ext: '7', contact_email: null, contact_title: null, contact_year: '2024', share_of_place: 1, source_url: 'https://example.gov' }
  it('shows the phone, the source and its year', () => {
    const html = renderToStaticMarkup(<LocalOffice d={{ available: true, continuum_of_care: office }} />)
    expect(html).toContain('555-0100 ext. 7')
    expect(html).toContain('2024')
  })
  it('is left out when we hold no contact', () => {
    expect(renderToStaticMarkup(<LocalOffice d={{ available: true, continuum_of_care: { ...office, contact_phone: null } }} />)).toBe('')
    expect(renderToStaticMarkup(<LocalOffice d={undefined} />)).toBe('')
  })
})

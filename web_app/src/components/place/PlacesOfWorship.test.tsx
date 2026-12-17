import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { fetchWorshipPlaces, worshipPlaces, type HelpResource } from '../../api/homelessResources'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { PlacesOfWorshipView } from './PlacesOfWorship'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))

const row = (o: Partial<HelpResource> = {}): HelpResource => ({
  resource_id: 'r1', name: 'Grace Church', resource_type: 'food_pantry', service_tags: ['food_pantry'], address: '1 Main St', city: 'Testville',
  state_code: 'AL', zip: '35401', phone: null, website_url: null, latitude: null, longitude: null, location_withheld: false,
  distance_miles: null, jurisdiction_id: 'j1', source: 'feedam', source_url: 'https://feed.example.org/1', attribution: 'Feed America', as_of: null, ...o,
})
const view = (items: HelpResource[], o = {}) =>
  renderToStaticMarkup(<PlacesOfWorshipView placeName="Testville" data={{ available: true, total: items.length, items, note: null, ...o }} />)

describe('Places of worship (#4319)', () => {
  it('lists every faith in the order the API gives, with the help and the neutral line', () => {
    const html = view([row(), row({ resource_id: 'r2', name: 'Masjid Omar', service_tags: ['shelter'] }), row({ resource_id: 'r3', name: 'Temple Israel' })])
    expect(html).toContain(NEUTRAL_LINE)
    expect(html.indexOf('Grace Church')).toBeLessThan(html.indexOf('Masjid Omar'))
    expect(html.indexOf('Masjid Omar')).toBeLessThan(html.indexOf('Temple Israel'))
    expect(html).toContain('Shelter · 1 Main St, Testville')
  })

  it('never offers a way to give, and names no faith', () => {
    const html = view([row({ faith_affiliation: 'Catholic Charities', is_faith_based: true })])
    expect(html).not.toMatch(/donat|give to|every\.org|\$/i)
    expect(html).not.toContain('Catholic')
  })

  it('is left out with no listings, when unavailable, and while loading', () => {
    expect(view([])).toBe('')
    expect(view([row()], { available: false })).toBe('')
    expect(renderToStaticMarkup(<PlacesOfWorshipView placeName="Testville" data={undefined} />)).toBe('')
  })

  it('joins two directories listing the same place, and leaves out a withheld row and one with no help named', () => {
    const p = worshipPlaces([
      row(),
      row({ resource_id: 'r2', name: 'GRACE CHURCH', service_tags: ['food_pantry', 'shelter'], attribution: 'HSD', phone: '205-555-0100' }),
      row({ resource_id: 'r3', name: 'Safe Chapel', location_withheld: true }),
      row({ resource_id: 'r4', name: 'Quiet Chapel', service_tags: ['women'] }),
    ])
    expect(p).toHaveLength(1)
    expect(p[0]).toMatchObject({ help: ['Food', 'Shelter'], phone: '205-555-0100' })
    expect(p[0]!.sources).toHaveLength(2)
  })

  it('asks the API for places of worship in this town', async () => {
    get.mockResolvedValue({ data: {} })
    await fetchWorshipPlaces('j1')
    expect(get).toHaveBeenCalledWith('/homeless-resources', { params: { jurisdiction_id: 'j1', place_of_worship: true, limit: 200 } })
  })
})

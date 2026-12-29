// The towns a search box offers (#5568).
import { afterEach, describe, expect, it, vi } from 'vitest'

const get = vi.fn()
vi.mock('../lib/api', () => ({ default: { get: (...a: unknown[]) => get(...a) } }))

import { fetchTowns, mayNameTown, placeLine, townsFromZip, TOWNS_OFFERED } from './townSuggestions'

afterEach(() => get.mockReset())

const place = (jurisdiction_id: string, name: string) => ({ layer: 'place', jurisdiction_id, name, state_code: 'AL' })

describe('towns by name', () => {
  it('asks for places whose name starts with the words, and opens each one’s own page', async () => {
    get.mockResolvedValue({
      data: {
        results: {
          jurisdictions: [
            { title: 'Testville', metadata: { jurisdiction_id: 'testville_01', type: 'city', county: 'Sample County', state: 'Alabama', state_code: 'AL' } },
            { title: 'Testing (Metro Testing and Sample County)', metadata: { jurisdiction_id: 'testing_02', type: 'city', state_code: 'TN' } },
            { title: 'No page', metadata: {} },
          ],
        },
      },
    })
    expect(await fetchTowns(' testv ')).toEqual([
      { label: 'Testville, AL', detail: 'City in Sample County, Alabama', icon: 'town', url: '/jurisdiction/testville_01', kind: 'Town' },
      { label: 'Testing, TN', detail: 'City in Tennessee', icon: 'town', url: '/jurisdiction/testing_02', kind: 'Town' },
    ])
    const [path, { params }] = get.mock.calls[0]
    expect(path).toBe('/search/')
    expect(params).toMatchObject({ q: 'testv', types: 'jurisdictions', name_starts: 'true', limit: TOWNS_OFFERED })
  })

  it('names the kind of place the way its state does', () => {
    expect(placeLine({ title: 'A', metadata: { type: 'town', state_code: 'NY', state: 'New York' } })).toBe('Town in New York')
    expect(placeLine({ title: 'A', metadata: { type: 'town', state_code: 'MI', state: 'Michigan' } })).toBe('Township in Michigan')
    // An area the Census drew, with no government, is not called a township.
    expect(placeLine({ title: 'A CCD', metadata: { type: 'town', state_code: 'AL', is_government: false } })).toBe('Census area in Alabama')
    // A village and a borough are not cities, and neither is a community with no government (Kendall, FL).
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '47', state: 'Ohio' } })).toBe('Village in Ohio')
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '43', state: 'Iowa', is_government: true } })).toBe('Town in Iowa')
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '57', state: 'Florida', is_government: false } })).toBe('Community in Florida')
    // Nothing is "in" itself.
    expect(placeLine({ title: 'A', metadata: { type: 'city', county: 'Same Name', state: 'Same Name' } })).toBe('City in Same Name')
    expect(placeLine({ title: 'A County', metadata: { type: 'county', county: 'A County', state_code: 'AL' } })).toBe('County in Alabama')
  })

  it('looks nothing up for a year or a lone letter', () => {
    for (const words of ['Auburn', 'Auburn, A', 'O’F', '35401']) expect(mayNameTown(words)).toBe(true)
    for (const words of ['2026 budget', 'a', '354', '']) expect(mayNameTown(words)).toBe(false)
  })
})

describe('towns by ZIP', () => {
  it('offers every town a ZIP covers, and the part outside a city as its county', () => {
    const offered = townsFromZip({
      zip: '00001',
      available: true,
      resolved: [{ ...place('sample_county', 'Sample County'), layer: 'county' }],
      questions: [{
        layer: 'place',
        choices: [
          { ...place('testville_01', 'Testville'), population_share: 0.7 },
          { ...place('sample_county', 'Sample County (unincorporated)'), population_share: 0.3 },
        ],
      }],
      special_districts: [],
    })
    expect(offered.map((o) => o.label)).toEqual(['Testville, AL', 'Outside a city, in Sample County, AL'])
    expect(offered[0]).toMatchObject({ url: '/jurisdiction/testville_01', detail: 'ZIP code 00001' })
  })

  it('offers none for a ZIP we don’t know (#5522)', async () => {
    get.mockResolvedValue({ data: { zip: '00000', available: true, resolved: [], questions: [] } })
    expect(await fetchTowns('00000')).toEqual([])
    expect(get.mock.calls[0][0]).toBe('/lookup/zip/00000')
  })
})

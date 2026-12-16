import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

import api from '../lib/api'
import { fetchZipLookup, specialDistrictsHref, specialDistrictsLabel } from './zipLookup'

const county = { county_jurisdiction_id: 'county_01125', county_name: 'Example County', state_code: 'AL', count: 1234 }

describe('Special districts in <County> (N) link (#2927)', () => {
  beforeEach(() => vi.mocked(api.get).mockReset())

  it('names the county and its real count, not the reader\'s own districts', () => {
    const label = specialDistrictsLabel(county)
    expect(label).toBe(`Special districts in Example County (${(1234).toLocaleString()})`)
    expect(label).not.toMatch(/your/i)
  })

  it('links the Places list narrowed to that county and state', () => {
    const url = new URL(specialDistrictsHref(county), 'http://x')
    expect(url.pathname).toBe('/jurisdictions')
    expect(url.searchParams.get('levels')).toBe('special_district')
    expect(url.searchParams.get('state')).toBe('AL')
    expect(url.searchParams.get('district_county')).toBe('county_01125')
  })

  it('keeps only complete counts above zero from the API', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      data: {
        zip: '35401', available: true, resolved: [], questions: [],
        special_districts: [county, { ...county, county_jurisdiction_id: 'county_x', count: 0 }, { county_name: 'No id' }],
      },
    } as never)
    const l = await fetchZipLookup('35401')
    expect(l.special_districts).toEqual([county])
  })

  it('no special_districts field means an empty list', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: { zip: '35401', available: false } } as never)
    expect((await fetchZipLookup('35401')).special_districts).toEqual([])
  })
})

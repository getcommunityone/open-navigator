// #2927: the ZIP lookup's "Special districts in <County> (N)" link opens Places narrowed to that county. The
// headline names the county (from the matched districts) and the state, and one click broadens to the whole state.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../components/PlaceClusterMap', () => ({ default: () => null }))

import JurisdictionsSearch from './JurisdictionsSearch'

const district = {
  result_type: 'jurisdiction',
  title: 'Example Fire Protection District',
  subtitle: 'Special District · Fire Protection',
  description: 'Special District · Fire Protection in Alabama',
  url: null,
  score: 1,
  metadata: {
    state: 'Alabama', state_code: 'AL', geoid: null, jurisdiction_id: 'special_district_1', type: 'special_district',
    county: 'Example County', population: null, website: null, district_function_code: '24',
    district_function: 'Fire Protection', is_tracked: false,
  },
}

function render(url: string, countyName: string | null, rows = [district]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  qc.setQueryData(['jurisdictions-search', '', ['special_district'], 'AL', '', '', '', '', 'county_01125', 0, false, 1], {
    query: '',
    total_results: rows.length,
    results: { jurisdictions: rows },
    pagination: { page: 1, limit: 20, offset: 0, total_pages: 1, has_next: false, has_prev: false },
    filters: { state: 'AL', district_county: 'county_01125', district_county_name: countyName },
  })
  qc.setQueryData(['special-district-functions', 'AL'], {
    functions: [{ code: '24', name: 'Fire Protection', districts: 400, tracked: 0 }],
  })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <JurisdictionsSearch />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const URL_COUNTY = '/jurisdictions?levels=special_district&state=AL&district_county=county_01125'

describe('Places: special districts in one county (#2927)', () => {
  it('names the county and state, with no statewide total', () => {
    const h = render(URL_COUNTY, 'Example County')
    expect(h).toContain('Special districts in Example County, Alabama')
    expect(h).not.toContain('400 special districts')
    expect(h).toContain('data-testid="district-county-scope"')
    expect(h).toContain('All of Alabama')
  })

  it('with no matching district the county is not guessed', () => {
    const h = render(URL_COUNTY, null, [])
    expect(h).toContain('Special districts in the chosen county, Alabama')
  })
})

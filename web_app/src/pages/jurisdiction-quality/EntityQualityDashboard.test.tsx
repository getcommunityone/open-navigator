import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import EntityQualityDashboard, { SpecialDistrictsRow, type QualityPayload } from './EntityQualityDashboard'

// #2759: the page counts real governments only and adds townships to the Towns tile.
// Fixture counts are test-only; they never reach a served path.
const row = (jurisdiction_type: string, total: number, withUrl: number) => ({
  jurisdiction_type,
  total_jurisdictions: total,
  with_primary_website: withUrl,
  pct_with_primary_website: (100 * withUrl) / total,
  with_primary_url_syntax_ok: withUrl,
  jurisdictions_touching_naco: 0,
  jurisdictions_touching_uscm: 0,
  jurisdictions_touching_nces: 0,
  jurisdictions_touching_gsa: 0,
  jurisdictions_touching_league: 0,
  jurisdictions_touching_wikidata: 0,
  jurisdictions_touching_override: 0,
})

const payload: QualityPayload = {
  generated_at: null,
  summary_by_type: [row('county', 100, 90), row('township', 1000, 100), row('school_district', 50, 40), row('state', 52, 52)],
  summary_municipality_by_place_kind: [
    { municipality_place_kind: 'incorporated_city', ...row('municipality', 200, 150) },
    { municipality_place_kind: 'incorporated_other', ...row('municipality', 300, 120) },
  ],
  candidates_by_source: [],
}

function render(): string {
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <EntityQualityDashboard data={payload} refreshOpen={false} setRefreshOpen={() => {}} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

it('says it counts governments only', () => {
  expect(render()).toContain('Counts governments only')
})

it('adds townships to the Towns tile (300 + 1,000 governments, 120 + 100 with a website)', () => {
  const html = render()
  expect(html).toContain('Towns &amp; Townships')
  expect(html).toContain('1,300')
})

// #2919: the special districts row and the Census list source.
it('shows the special districts row from the export, and nothing without it', () => {
  const html = renderToStaticMarkup(<SpecialDistrictsRow row={{ entity: 'special_district', total: 400, with_website: 100, tracked: 7 }} />)
  expect(html).toContain('Special districts')
  expect(html).toContain('400 districts')
  expect(html).toContain('100 with a website (25.0%)')
  expect(html).toContain('7 tracked')
  expect(renderToStaticMarkup(<SpecialDistrictsRow row={null} />)).toBe('')
  expect(renderToStaticMarkup(<SpecialDistrictsRow row={undefined} />)).toBe('')
  expect(renderToStaticMarkup(<SpecialDistrictsRow row={{ entity: 'special_district', total: 0, with_website: 0, tracked: 0 }} />)).toBe('')
})

it('the page draws the special districts row only when the export carries it', () => {
  expect(render()).not.toContain('jmq-special-districts-row')
  const withRow = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <EntityQualityDashboard
          data={{ ...payload, special_district: { entity: 'special_district', total: 400, with_website: 100, tracked: 7 } }}
          refreshOpen={false}
          setRefreshOpen={() => {}}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  expect(withRow).toContain('jmq-special-districts-row')
})


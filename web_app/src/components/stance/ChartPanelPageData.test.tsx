// #1756: a chart panel draws the page's own copy of its dataset, so the headline (built from that copy) and the chart
// first paint in the same commit. Test-only records: nothing here is served by the app.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const fetchChartData = vi.fn()
vi.mock('../../api/stance', async (orig) => ({ ...(await orig<object>()), fetchChartData: (...a: unknown[]) => fetchChartData(...a) }))

import ChartPanel from './ChartPanel'
import { chartSpec, type ChartData } from '../../utils/stanceGame'

const mention = (id: string) => ({
  data_center_meeting_mention_id: id,
  video_id: id,
  video_url: `https://example.gov/meeting/${id}`,
  jump_url: `https://example.gov/meeting/${id}`,
  meeting_title: `Meeting ${id}`,
  meeting_date: '2026-05-26',
  jurisdiction_name: 'Testville',
  state_code: 'NC',
  passage_index: 1,
  start_seconds: null,
  evidence: 'x',
  match_terms: [],
  match_strength: 'data_center',
})
const res = {
  scope: { level: 'state', state_code: 'NC' },
  counts: { passages: 2, meetings: 2, site_specific: 0 },
  items: [mention('a'), mention('b')],
} as unknown as ChartData

function render(pageData: { data: ChartData | undefined; status: 'loading' | 'error' | 'ready' }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ChartPanel chartKey="meeting-mentions" round={1} enabled stateCode="NC" stateName="North Carolina" scopeLabel="North Carolina" pageData={pageData} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ChartPanel draws the page data it is given (#1756)', () => {
  it('draws the chart from the page copy, with an empty query cache', () => {
    const title = chartSpec('meeting-mentions', res, 'North Carolina')?.title
    expect(title).toBeTruthy()
    const html = render({ data: res, status: 'ready' })
    expect(html).toContain(`aria-label="${title}"`)
  })

  it('waits on the page while the page is loading, and never fetches its own copy', () => {
    const html = render({ data: undefined, status: 'loading' })
    expect(html).not.toContain('Meeting a')
    expect(fetchChartData).not.toHaveBeenCalled()
  })
})

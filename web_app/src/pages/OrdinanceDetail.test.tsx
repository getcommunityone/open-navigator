import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchOrdinance, type OrdinanceDetailResponse } from '../api/ordinances'
import OrdinanceDetail from './OrdinanceDetail'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))
const mockedGet = vi.mocked(api.get)

// Synthetic records for the view; not real ordinances.
const UID = 'a'.repeat(32)
const base: OrdinanceDetailResponse = {
  available: true,
  ordinance: {
    local_legislation_id: UID,
    item_subtype: 'ordinance',
    jurisdiction_id: 'test_place_al',
    jurisdiction_name: 'Testville',
    state_code: 'ZZ',
    identifier: 'Ord. T-1',
    title: 'Test title',
    status: 'enacted',
    status_raw: 'Adopted',
    source_url: 'https://example.test/meeting/1',
    introduced_date: '2026-01-05',
    final_action_date: '2026-02-09',
  },
  actions: [
    {
      local_legislation_action_id: 'a1',
      meeting_date: '2026-01-05',
      action: 'first_reading',
      yes_count: null,
      no_count: null,
      action_text: 'First reading of Ord. T-1',
      source: 'openpublica',
      meeting_id: 'op-1',
      event_meeting_id: null,
    },
    {
      local_legislation_action_id: 'a2',
      meeting_date: '2026-02-09',
      action: 'adopted',
      yes_count: 5,
      no_count: 0,
      action_text: null,
      source: 'event_bill',
      meeting_id: null,
      event_meeting_id: 77,
    },
  ],
  actions_available: true,
}

function render(seed: OrdinanceDetailResponse | null) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['ordinance', UID], seed)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/ordinances/${UID}`]}>
        <Routes>
          <Route path="/ordinances/:ordinanceUid" element={<OrdinanceDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Ordinance detail page (#237)', () => {
  beforeEach(() => mockedGet.mockReset())

  it('shows the ordinance, its place, dates, meeting record and what happened', () => {
    const html = render(base)
    expect(html).toContain('Ord. T-1: Test title')
    expect(html).toContain('Testville, ZZ')
    expect(html).toContain('Summary')
    expect(html).toContain('Ord. T-1 is a local ordinance in Testville. Its recorded status is enacted, with final action on February 9, 2026.')
    expect(html).toContain('The most recent action on record is adopted, 5 to 0 on February 9, 2026.')
    expect(html).toContain('Enacted')
    expect(html).toContain('January 5, 2026')
    expect(html).toContain('February 9, 2026')
    expect(html).toContain('href="https://example.test/meeting/1"')
    expect(html.indexOf('What happened')).toBeLessThan(html.indexOf('View the meeting record'))
    expect(html).toContain('First reading')
    expect(html).toContain('First reading of Ord. T-1')
    // A tally shows only where it was recorded; a missing one is never shown as 0.
    expect(html).toContain('Adopted, 5 to 0')
    expect(html).not.toContain('First reading, ')
    expect(html).toContain('href="/meetings/77"')
    // The model holds no text: the page says so instead of showing an empty ordinance.
    expect(html).toContain('We don&#x27;t hold the text of this ordinance yet')
  })

  it("shows the source's own wording, labelled, when status is null, and says when no action is on record", () => {
    const html = render({ ...base, ordinance: { ...base.ordinance!, status: null, status_raw: 'Tabled' }, actions: [] })
    expect(html).toContain("Tabled (the source&#x27;s wording)")
    expect(html).toContain('No actions on record.')
  })

  it('links an Open Publica action to its meeting page', () => {
    const html = render(base)
    expect(html).toContain('href="/meetings/openpublica/op-1"')
  })

  it('says the actions are not published yet rather than "none"', () => {
    const html = render({ ...base, actions: [], actions_available: false })
    expect(html).toContain('The record of what happened to it isn&#x27;t published yet.')
    expect(html).not.toContain('No actions on record.')
  })

  it('names an amendment as one', () => {
    const html = render({ ...base, ordinance: { ...base.ordinance!, item_subtype: 'ordinance_amendment' } })
    expect(html).toContain('An amendment to an ordinance · Testville, ZZ')
  })

  it('says records are not published yet when available is false', () => {
    const html = render({ available: false, ordinance: null, actions: [], actions_available: true })
    expect(html).toContain("Ordinance records aren&#x27;t published yet")
  })

  it('says not found on a 404', async () => {
    mockedGet.mockRejectedValueOnce({ response: { status: 404 } })
    expect(await fetchOrdinance(UID)).toBeNull()
    expect(render(null)).toContain('Ordinance not found')
  })

  it('rethrows other errors', async () => {
    mockedGet.mockRejectedValueOnce({ response: { status: 503 } })
    await expect(fetchOrdinance(UID)).rejects.toBeTruthy()
  })
})

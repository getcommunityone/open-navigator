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
    ordinance_uid: UID,
    jurisdiction_id: 'test_place_al',
    platform_code: 'test',
    identifier: 'Ord. T-1',
    title: 'Test title',
    status: 'enacted',
    status_raw: 'Adopted',
    full_text: 'Section 1.\nTest body line.',
    source_url: 'https://example.test/ord/t-1',
    introduced_date: '2026-01-05',
    final_action_date: '2026-02-09',
  },
  amendments: [
    {
      amendment_uid: 'am1',
      identifier: 'Amend. 1',
      description: 'Changes section 1.',
      amended_date: '2026-03-02',
      source_url: 'https://example.test/amend/1',
    },
    { amendment_uid: 'am2', identifier: null, description: null, amended_date: null, source_url: 'https://example.test/amend/2' },
  ],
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

  it('shows a full ordinance with its text, dates, source and amendments', () => {
    const html = render(base)
    expect(html).toContain('Ord. T-1: Test title')
    expect(html).toContain('Enacted')
    expect(html).toContain('January 5, 2026')
    expect(html).toContain('February 9, 2026')
    expect(html).toContain('Test body line.')
    expect(html).toContain('href="https://example.test/ord/t-1"')
    expect(html).toContain('href="https://example.test/amend/1"')
    expect(html).toContain('href="https://example.test/amend/2"')
    expect(html).toContain('Changes section 1.')
  })

  it("shows the source's own wording, labelled, when status is null", () => {
    const html = render({ ...base, ordinance: { ...base.ordinance!, status: null, status_raw: 'Adopted' }, amendments: [] })
    expect(html).toContain("Adopted (the source&#x27;s wording)")
    expect(html).toContain('No amendments on file.')
  })

  it('says records are not published yet when available is false', () => {
    const html = render({ available: false, ordinance: null, amendments: [] })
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

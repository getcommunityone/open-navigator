// The Jobs promised section (release review v1.0.0-rc.1, 2026-12-18). Claims here are test fixtures, not records.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { JobClaim } from '../api/dataCenters'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))

import DataCenters from './DataCenters'

const KEY = ['data-centers', 'job-claims', null, null]

function page(seed: unknown | 'error') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
  if (seed === 'error') qc.getQueryCache().build(qc, { queryKey: KEY }).setState({ status: 'error', error: new Error('x'), fetchStatus: 'idle', data: undefined })
  else qc.setQueryData(KEY, seed)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/data-centers']}>
        <DataCenters />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const claim: JobClaim = {
  job_claim_id: 'c1', event_meeting_id: 1, phase: 'construction', quote: 'about 300 construction jobs', headcount_low: 300, headcount_high: 300,
  body_name: 'City Council', meeting_date: '2026-11-03', video_id: null,
} as JobClaim // prettier-ignore

describe('Jobs promised', () => {
  it('is left out when no claim is on record in scope', () => {
    const html = page({ items: [], totals: { construction: 0, operations: 0 }, scope: {} })
    expect(html).not.toContain('Jobs promised')
    expect(html).not.toContain('No jobs claims found')
  })
  it('shows the heading and the quote when there is a claim', () => {
    const html = page({ items: [claim], totals: { construction: 1, operations: 0 }, scope: {} })
    expect(html).toContain('Jobs promised')
    expect(html).toContain('about 300 construction jobs')
  })
  it('still offers Retry when the claims could not be loaded', () => {
    const html = page('error')
    expect(html).toContain('Couldn&#x27;t load jobs claims.')
    expect(html).toContain('Retry')
  })
})

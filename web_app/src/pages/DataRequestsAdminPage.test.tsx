// #2869: the data requests page shows type, dates and value, and flags overdue dates on open requests.
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { DayCell, filterByKind, KIND_LABEL } from './DataRequestsAdminPage'
import type { DataRequest } from '../api/dataRequests'

const row = (kind: DataRequest['kind'], number: number): DataRequest => ({
  number,
  title: 't',
  url: 'u',
  organization: null,
  source: null,
  source_url: null,
  send_to: null,
  draft_url: null,
  status: 'sent',
  state: 'open',
  updated_at: '2026-12-09T00:00:00Z',
  kind,
  requested_on: null,
  granted_on: null,
  expected_on: null,
  renews_on: null,
  value: null,
  related: [],
})

describe('DayCell', () => {
  it('shows a dash when the date is unknown', () => {
    expect(renderToStaticMarkup(<DayCell day={null} open today="2026-12-09" />)).toBe('—')
  })
  it('flags a past date on an open request as overdue', () => {
    const html = renderToStaticMarkup(<DayCell day="2026-12-01" open today="2026-12-09" />)
    expect(html).toContain('text-red-700')
    expect(html).toContain('overdue')
  })
  it('does not flag a future date, or a past date on a closed request', () => {
    expect(renderToStaticMarkup(<DayCell day="2027-01-01" open today="2026-12-09" />)).toBe('2027-01-01')
    expect(renderToStaticMarkup(<DayCell day="2026-12-01" open={false} today="2026-12-09" />)).toBe('2026-12-01')
  })
})

describe('filterByKind', () => {
  const rows = [row('data', 1), row('api', 2), row('grant', 3)]
  it('keeps every row for All or an unknown value', () => {
    expect(filterByKind(rows, null)).toHaveLength(3)
    expect(filterByKind(rows, 'nope')).toHaveLength(3)
  })
  it('keeps only the chosen type', () => {
    expect(filterByKind(rows, 'grant').map((r) => r.number)).toEqual([3])
    expect(KIND_LABEL.api).toBe('API access')
  })
})

// #4620: Coming up tells a failed load from an empty list, and a county roll-up does not fetch.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { EditionDetail, EditionLine } from '../api/editions'
import type { UpcomingMeeting } from '../api/townUpcomingMeetings'

const fetchTownUpcomingMeetings = vi.fn()
vi.mock('../api/townUpcomingMeetings', () => ({
  fetchTownUpcomingMeetings: (...args: unknown[]) => fetchTownUpcomingMeetings(...args),
}))

import { useTownComingUp, type TownComingUp } from './useTownComingUp'

const TODAY = '2026-12-18'

const meeting = (over: Partial<UpcomingMeeting> = {}): UpcomingMeeting =>
  ({
    topic_upcoming_id: 'm1',
    title: 'Town Council',
    date: '2026-12-22',
    time: '5:30 PM',
    location: 'Council Chamber',
    source_url: 'https://example.gov/agenda',
    ...over,
  }) as UpcomingMeeting

const line = (over: Partial<EditionLine> = {}): EditionLine =>
  ({
    weekly_edition_item_id: 'u1',
    title: 'County Commission',
    source_url: 'https://example.gov/county',
    occurred_on: '2026-12-22',
    rank_in_section: 1,
    from_name: 'Test County, Alabama',
    ...over,
  }) as EditionLine

const edition = (next: EditionLine[]): EditionDetail =>
  ({
    week_start: '2026-12-14',
    edition_kind: 'county_rollup',
    sections: { decisions: [], meetings: [], next_week: next },
  }) as unknown as EditionDetail

function read(qc: QueryClient, props: Parameters<typeof useTownComingUp>[0]): TownComingUp {
  let got: TownComingUp | null = null
  function Probe() {
    got = useTownComingUp(props)
    return null
  }
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <Probe />
    </QueryClientProvider>,
  )
  return got!
}

beforeEach(() => {
  fetchTownUpcomingMeetings.mockReset()
})

describe('useTownComingUp (#4620)', () => {
  it('returns the posted meetings on success', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    qc.setQueryData(['town-upcoming-meetings', 't_1'], { items: [meeting()] })
    const got = read(qc, { id: 't_1', rollup: false, newest: null, today: TODAY, ready: true })
    expect(got.isPending).toBe(false)
    expect(got.isError).toBe(false)
    expect(got.items.map((i) => i.title)).toEqual(['Town Council'])
  })

  it('is pending while the meetings load, and is not an empty list', () => {
    fetchTownUpcomingMeetings.mockReturnValue(new Promise(() => {}))
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const got = read(qc, { id: 't_1', rollup: false, newest: null, today: TODAY, ready: true })
    expect(got.isPending).toBe(true)
    expect(got.isError).toBe(false)
    expect(got.items).toEqual([])
  })

  it('is an error when the load fails, and Retry fetches again', async () => {
    fetchTownUpcomingMeetings.mockRejectedValue(new Error('down'))
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    await qc.fetchQuery({
      queryKey: ['town-upcoming-meetings', 't_1'],
      queryFn: () => fetchTownUpcomingMeetings('t_1'),
    }).catch(() => undefined)
    const failed = read(qc, { id: 't_1', rollup: false, newest: null, today: TODAY, ready: true })
    expect(failed.isError).toBe(true)
    expect(failed.isPending).toBe(false)
    expect(failed.items).toEqual([])
    fetchTownUpcomingMeetings.mockResolvedValue({ items: [meeting()] })
    failed.refetch()
    await vi.waitFor(() => expect(fetchTownUpcomingMeetings).toHaveBeenCalledTimes(2))
  })

  it('a county roll-up uses the edition and does not fetch', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const got = read(qc, {
      id: 'c_1',
      rollup: true,
      newest: edition([line()]),
      today: TODAY,
      ready: true,
    })
    expect(fetchTownUpcomingMeetings).not.toHaveBeenCalled()
    expect(got.isPending).toBe(false)
    expect(got.isError).toBe(false)
    expect(got.items.map((i) => i.title)).toEqual(['County Commission'])
  })
})

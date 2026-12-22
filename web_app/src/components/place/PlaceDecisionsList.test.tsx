import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import {
  decisionVideoHref,
  formatDecisionAmount,
  formatDecisionVoteLabel,
  PlaceDecisionsView,
} from './PlaceDecisionsList'
import { fetchPlaceDecisions, type PlaceDecisionItem } from '../../api/placeDecisions'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))

const sample = (over: Partial<PlaceDecisionItem> = {}): PlaceDecisionItem => ({
  meeting_decision_item_id: 'd1',
  video_id: 'v1',
  item_id: 'I9',
  title: 'Contract with KNA Builders for River Run Park maintenance building',
  result: 'passed',
  ayes: 4,
  nays: 0,
  is_split: false,
  amount_usd: 505000,
  location_text: ['River Run Park'],
  location_lat: 33.23,
  location_lon: -87.58,
  businesses: ['KNA Builders Incorporated'],
  topic_id: null,
  topic_query_id: null,
  topic_title: null,
  start_seconds: 120,
  meeting_date: '2026-05-04',
  jurisdiction_id: 'northport_0155200',
  state_code: 'AL',
  state: 'Alabama',
  video_url: 'https://www.youtube.com/watch?v=v1',
  ...over,
})

describe('PlaceDecisionsList', () => {
  it('renders neutral line, tally, amount, pinned vs unpinned location, organizations and video timestamp', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <PlaceDecisionsView
          placeName="Northport"
          items={[
            sample(),
            sample({
              meeting_decision_item_id: 'd2',
              item_id: 'I3',
              title: 'Engineering contract for new City Hall',
              result: 'failed',
              ayes: 1,
              nays: 2,
              is_split: true,
              amount_usd: 52_000_000,
              location_text: ['Main Street'],
              location_lat: null,
              location_lon: null,
              businesses: [],
              topic_id: 100001,
              topic_query_id: 'data-centers',
              topic_title: 'Data centers',
              start_seconds: 45,
            }),
          ]}
          closeCount={1}
          filter="all"
          pending={false}
          onFilterChange={() => {}}
        />
      </MemoryRouter>,
    )

    expect(html).toContain(NEUTRAL_LINE)
    expect(html).toContain('Passed 4–0')
    expect(html).toContain('Failed 1–2')
    expect(html).toContain('$505,000')
    expect(html).toContain('$52 million')
    expect(html).toContain('Pinned: River Run Park')
    expect(html).toContain('Location: Main Street')
    expect(html).toContain('Organizations: KNA Builders Incorporated')
    expect(html).toContain('Close and failed (1)')
    expect(html).toContain('t=120s')
    expect(html).toContain('/stories/data-centers')
  })

  it('formats helper values cleanly', () => {
    expect(formatDecisionAmount(null)).toBeNull()
    expect(formatDecisionAmount(0)).toBeNull()
    expect(formatDecisionAmount(75592.38)).toBe('$75,592.38')
    expect(formatDecisionAmount(1_500_000_000)).toBe('$1.5 billion')
    expect(formatDecisionVoteLabel(sample({ result: 'tabled', ayes: null, nays: null }))).toBe('Tabled')
    expect(decisionVideoHref('https://www.youtube.com/watch?v=abc', 95)).toBe(
      'https://www.youtube.com/watch?v=abc&t=95s',
    )
    expect(decisionVideoHref('javascript:alert(1)', 10)).toBeNull()
  })

  it('calls the place decisions endpoint with filter and limit', async () => {
    get.mockResolvedValueOnce({
      data: {
        jurisdiction_id: 'northport_0155200',
        filter: 'close',
        items: [],
        total: 0,
        close_count: 0,
      },
    })
    await fetchPlaceDecisions('northport_0155200', 'close', 25)
    expect(get).toHaveBeenCalledWith('/places/northport_0155200/decisions', {
      params: { filter: 'close', limit: 25 },
    })
  })
})

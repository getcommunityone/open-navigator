// @vitest-environment node
// The reader's own town beside the Local issues map (#5791): the decisions its own page leads with, or no card at all.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import { townMeetingsQuery } from '../../api/townMeetings'
import { leadMeetings } from '../../pages/town/TownFrontPage'
import { townPost } from '../feed/posts'
import ExplorerMapLayout from './ExplorerMapLayout'
import OwnTownCard from './OwnTownCard'

const TOWN = { id: 'testville_0100001', label: 'Testville, AL' }
let towns: { id: string; label: string }[] = [TOWN]
let wide = true
vi.mock('../../hooks/useMyTowns', () => ({ useOwnTowns: () => ({ towns, pending: false, failed: false }) }))
vi.mock('../../hooks/useMediaQuery', () => ({ useMediaQuery: () => wide }))

const meeting = (n: number, lead: Record<string, unknown> | null): MeetingCard =>
  ({
    meeting_id: `m${n}`, video_id: `video${n}`, title: 'City Council Meeting', date: `2026-10-0${9 - n}`, jurisdiction_id: TOWN.id,
    jurisdiction: 'Testville', state_code: 'AL', analyzed: true,
    lead_decision: lead && { event_decision_id: `d${n}`, decision_headline: `Test plan ${n}`, decision_statement: `The council approved test plan ${n}.`, outcome: 'approved', yes: 5, no: 0, ...lead },
  }) as unknown as MeetingCard

const held = [
  meeting(1, {}),
  meeting(2, { outcome: 'discussed' }),
  meeting(3, { decision_headline: 'Rezoning of (address removed) approved' }),
  meeting(4, {}),
  meeting(5, null),
  meeting(6, {}),
  meeting(7, {}),
]

function draw(state: string | null, meetings: MeetingCard[] | undefined = held) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (meetings) for (const t of towns) qc.setQueryData(townMeetingsQuery(t.id).queryKey, meetings)
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><OwnTownCard state={state} /></MemoryRouter></QueryClientProvider>)
}

beforeEach(() => {
  towns = [TOWN]
  wide = true
})

describe('the reader’s own town beside the map (#5791)', () => {
  it('leads with the decisions the town’s own page leads with, each with its result, date and our page', () => {
    const html = draw('AL')
    expect(html).toContain('Latest decisions in Testville')
    const links = [...html.matchAll(/href="(\/decisions\/[^"]+)"/g)].map((m) => m[1])
    expect(links).toEqual(['/decisions/d1', '/decisions/d4', '/decisions/d6'])
    const { shown, decided } = leadMeetings(held)
    expect(decided).toBe(true)
    expect(links.slice(0, shown.length)).toEqual(shown.map((m) => townPost(m).decisionUrl))
    expect(html).toContain('Approved, 5–0 vote')
    expect(html).toContain('Oct 8, 2026')
    expect(html).toContain('href="/jurisdiction/testville_0100001"')
    expect(html).not.toContain('address removed')
  })

  it('isn’t there with no town, on another state’s map, on the country’s, for a county, or with no decision on record', () => {
    expect(draw('GA')).toBe('')
    expect(draw(null)).toBe('')
    expect(draw('AL', [meeting(2, { outcome: 'discussed' }), meeting(5, null)])).toBe('')
    towns = []
    expect(draw('AL')).toBe('')
    towns = [{ id: 'test-county_01001', label: 'Test County, AL' }]
    expect(draw('AL')).toBe('')
  })

  it('keeps its place while the town’s meetings load', () => {
    expect(draw('AL', undefined)).toContain('Latest decisions in Testville')
  })
})

describe('where the first card stands', () => {
  const layout = () =>
    renderToStaticMarkup(<ExplorerMapLayout map={() => <i>map</i>} state="AL" onState={() => {}} status="" first={<i>first</i>} aside={<i>aside</i>}><i>under</i></ExplorerMapLayout>)
  const order = (html: string) => ['map', 'first', 'under', 'aside'].sort((a, b) => html.indexOf(`<i>${a}</i>`) - html.indexOf(`<i>${b}</i>`))

  it('heads the right column on a wide screen, and comes right after the map on a phone, once', () => {
    expect(order(layout())).toEqual(['map', 'under', 'first', 'aside'])
    wide = false
    expect(order(layout())).toEqual(['map', 'first', 'under', 'aside'])
    expect(layout().match(/<i>first<\/i>/g)).toHaveLength(1)
  })
})

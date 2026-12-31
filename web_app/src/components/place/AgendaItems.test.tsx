import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import type { PlaceIdentity } from '../../api/places'
import { meetingPost } from '../feed/posts'
import AgendaItems, { ComingAgenda } from './AgendaItems'
import LatestMeetingsList from './LatestMeetingsList'

// #5814: test stand-ins, not warehouse rows.
const agenda = {
  title: 'Agenda', date: '2026-12-08', city: 'Testville', state_code: 'AL', video_id: null, analyzed: false, meeting_id: null,
  source: 'platform', platform_meeting_id: 'p1', platform: 'civicplus_agenda_center', platform_label: 'CivicPlus Agenda Center',
  record_label: 'Agenda', source_url: 'https://a.gov/AgendaCenter/1', agenda_url: 'https://a.gov/AgendaCenter/1',
  agenda_items: ['Rezoning of the old mill', 'Award of the 2027 paving contract'], decision_count: 0, question_count: 0,
} as unknown as MeetingCard
const place = { jurisdiction_id: 'testville_0100000', name: 'Testville', state_code: 'AL' } as unknown as PlaceIdentity

describe('what a meeting still to come is about (#5889)', () => {
  const draw = (over: object) => renderToStaticMarkup(<ComingAgenda meeting={{ agenda_url: null, canceled: false, ...over }} />)
  const agenda_url = 'https://example.gov/agenda.pdf'
  const last = { last_meeting_date: '2026-12-14', last_meeting_items: ['Paving of Mill Road', 'Library roof', 'A third'] }

  it('is at most two of its items, each held to two lines', () => {
    const html = draw({ agenda_url, agenda_items: ['Rezoning of the old mill', 'Paving contract', 'A third'] })
    expect(html).toContain('On the agenda')
    expect(html.split('<li class="line-clamp-2">').length - 1).toBe(2)
    expect(html).not.toContain('A third')
  })
  it('without an agenda says so, then gives the last meeting’s items under its own date, quieter', () => {
    const html = draw(last)
    expect(html).toMatch(/No agenda on file yet.*At its last meeting, Dec 14:.*Paving of Mill Road.*Library roof/s)
    expect(html).not.toContain('A third')
    // Never read as what is coming.
    expect(html).not.toContain('On the agenda')
    expect(draw({})).toContain('No agenda on file yet')
    expect(draw({})).not.toContain('last meeting')
  })
  it('says nothing of an agenda we could pick no item from, nor of a canceled meeting', () => {
    expect(draw({ agenda_url, agenda_items: [], ...last })).toBe('')
    expect(draw({ canceled: true, ...last })).toBe('')
  })
})

describe('what is on the agenda (#5814)', () => {
  it("lists the items on a town's latest meeting", () => {
    const html = renderToStaticMarkup(<MemoryRouter><LatestMeetingsList meetings={[agenda]} place={place} /></MemoryRouter>)
    expect(html).toContain('Public meeting')
    expect(html).toContain('On the agenda')
    expect(html).toContain('Rezoning of the old mill')
    expect(html).toContain('Award of the 2027 paving contract')
  })
  it('says nothing when the agenda has not been read', () => {
    expect(renderToStaticMarkup(<AgendaItems items={[]} />)).toBe('')
    expect(renderToStaticMarkup(<AgendaItems items={null} />)).toBe('')
  })
  it('gives the feed its sentence', () => {
    expect(meetingPost(agenda).sentence).toBe('On the agenda: Rezoning of the old mill; Award of the 2027 paving contract')
  })
})

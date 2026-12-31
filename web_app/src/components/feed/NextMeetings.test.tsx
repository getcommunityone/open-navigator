// @vitest-environment node
// The next public meetings beside the feed (#5566). Every place here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

import type { NextMeeting } from '../../api/meetings'
import { NextMeetingsView, NoMeetings, soonest } from './NextMeetings'

const meeting = (id: string, day: string, over: Partial<NextMeeting> = {}): NextMeeting => ({
  upcoming_meeting_id: id, jurisdiction_id: 'testville_0100001', place_name: 'Testville', state_code: 'AL', title: `Board ${id}`, meeting_date: day,
  start_time: null, agenda_url: null, canceled: false, ...over,
})
const testville = { id: 'testville_0100001', name: 'Testville, AL' }
type Props = Parameters<typeof NextMeetingsView>[0]
const draw = (over: Partial<Props>) =>
  renderToStaticMarkup(<MemoryRouter><NextMeetingsView towns={[testville]} stateName={null} answers={[]} pending={false} failed={false} {...over} /></MemoryRouter>)

describe('the next public meetings', () => {
  it('gives each one its date, its name in plain words and its place, and a time only when we have one', () => {
    const html = draw({ answers: [{ items: [meeting('a', '2026-12-30', { start_time: '6:00 PM' }), meeting('b', '2026-12-31')], total: 2 }] })
    expect(html).toContain('Board a')
    expect(html).toContain('6:00 PM · Testville, AL')
    expect(html.split(' PM').length - 1).toBe(1)
    expect(html.split('data-testid="date-badge"').length - 1).toBe(2)
    // We hold no page for a meeting to come, so its name is no link (#4912).
    expect(html).not.toMatch(/<a [^>]*>Board/)
  })

  it('links the posted agenda on its own, and says that is what it is', () => {
    const html = draw({ answers: [{ items: [meeting('a', '2026-12-30', { agenda_url: 'https://example.org/agenda.pdf' })], total: 1 }] })
    expect(html).toMatch(/<a href="https:\/\/example\.org\/agenda\.pdf" target="_blank"[^>]*>View the agenda<\/a>/)
  })

  it('says what each is about above the agenda link, on a phone too (#5889)', () => {
    const items = [
      meeting('a', '2026-12-30', { agenda_url: 'https://example.org/agenda.pdf', agenda_items: ['Rezoning of the old mill'] }),
      meeting('b', '2026-12-31', { last_meeting_date: '2026-12-14', last_meeting_items: ['Paving of Mill Road'] }),
    ]
    for (const shown of [3, 1]) expect(draw({ answers: [{ items, total: 2 }], shown })).toMatch(/On the agenda.*Rezoning of the old mill.*View the agenda/s)
    expect(draw({ answers: [{ items, total: 2 }] })).toMatch(/Board b.*No agenda on file yet.*At its last meeting, Dec 14:.*Paving of Mill Road/s)
  })

  it('has the number the town’s Meetings tab shows, and opens that tab', () => {
    const items = [meeting('a', '2026-12-30'), meeting('b', '2026-12-31'), meeting('c', '2027-01-04')]
    const html = draw({ answers: [{ items, total: 12 }] })
    expect(html).toMatch(/<a [^>]*href="\/jurisdiction\/testville_0100001\/meetings"[^>]*>See all 12 upcoming meetings<\/a>/)
    expect(draw({ answers: [{ items, total: 3 }] })).not.toContain('See all')
  })

  it('is the soonest of several towns’ lists', () => {
    const lists = [[meeting('a', '2026-12-31')], [meeting('b', '2026-12-30'), meeting('c', '2027-01-04')]]
    expect(soonest(lists, 2).map((m) => m.upcoming_meeting_id)).toEqual(['b', 'a'])
    expect(draw({ towns: [testville, { id: 'x', name: 'Otherton, AL' }], answers: lists.map((items) => ({ items, total: 9 })) })).toContain('>Your towns<')
  })

  it('names its scope, and says the country’s list is only a few of them', () => {
    expect(draw({ towns: [], answers: [{ items: [meeting('a', '2026-12-30')], total: null }] })).toContain('National · a few with an agenda posted')
    expect(draw({ towns: [], stateName: 'Alabama' })).toContain('Alabama · a few with an agenda posted')
  })

  it('with none on record, has one way on: the town’s own schedule, else its Meetings page (#5798)', () => {
    const ours = <NoMeetings town={testville} schedule={null} />
    expect(draw({ wayOn: ours })).toMatch(/<a [^>]*href="\/jurisdiction\/testville_0100001\/meetings"[^>]*>See Testville’s past meetings<\/a>/)
    expect(draw({ wayOn: <NoMeetings town={testville} schedule="https://example.gov/meetings" /> })).toMatch(/<a href="https:\/\/example\.gov\/meetings" target="_blank"[^>]*>See Testville’s own schedule<\/a>/)
    // Not while we ask, when we couldn't, or when there is a meeting to show.
    expect(draw({ wayOn: ours, pending: true })).not.toContain('past meetings')
    expect(draw({ wayOn: ours, failed: true })).not.toContain('past meetings')
    expect(draw({ wayOn: ours, answers: [{ items: [meeting('a', '2026-12-30')], total: 1 }] })).not.toContain('past meetings')
  })

  it('shows one on a phone, and says when we hold none or could not ask', () => {
    const items = [meeting('a', '2026-12-30'), meeting('b', '2026-12-31')]
    const one = draw({ answers: [{ items, total: 2 }], shown: 1 })
    expect(one).toContain('>Next public meeting</h2>')
    expect(one).not.toContain('Board b')
    expect(draw({})).toContain('We have no upcoming meetings on record for Testville, AL.')
    // That line names the town, so the scope isn't said twice (#5861). A state's empty list keeps it.
    expect(draw({})).not.toContain('next-meetings-scope')
    expect(draw({ towns: [], stateName: 'Alabama' })).toContain('next-meetings-scope')
    expect(draw({ failed: true })).toMatch(/role="alert"[^>]*>The next meetings could not be loaded right now\./)
  })
})

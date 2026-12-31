import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import type { PlaceIdentity } from '../../api/places'
import { meetingPost } from '../feed/posts'
import AgendaItems from './AgendaItems'
import LatestMeetingsList from './LatestMeetingsList'

// #5814: test stand-ins, not warehouse rows.
const agenda = {
  title: 'Agenda', date: '2026-12-08', city: 'Testville', state_code: 'AL', video_id: null, analyzed: false, meeting_id: null,
  source: 'platform', platform_meeting_id: 'p1', platform: 'civicplus_agenda_center', platform_label: 'CivicPlus Agenda Center',
  record_label: 'Agenda', source_url: 'https://a.gov/AgendaCenter/1', agenda_url: 'https://a.gov/AgendaCenter/1',
  agenda_items: ['Rezoning of the old mill', 'Award of the 2027 paving contract'], decision_count: 0, question_count: 0,
} as unknown as MeetingCard
const place = { jurisdiction_id: 'testville_0100000', name: 'Testville', state_code: 'AL' } as unknown as PlaceIdentity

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

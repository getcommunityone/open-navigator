// #4400: a town's next meetings. Test-only meetings: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { asUpcomingItem, type MeetingParticipation, type UpcomingMeeting } from '../../api/townUpcomingMeetings'
import { bodyLine, meetingDay, MeetingParticipationCard, NONE_ON_RECORD, TownComingUpList } from './TownComingUp'

const PLACE = { name: 'Testville', state: 'Alabama', state_code: 'AL' }
const m = (over: Partial<UpcomingMeeting> = {}): UpcomingMeeting => ({
  upcoming_meeting_id: 'a'.repeat(32), date: '2031-04-01', time: '6:00 PM', body_name: 'City Council', title: 'City Council Meeting',
  location: 'Test Hall', source_url: 'https://example.gov/cal', tentative: false, canceled: false, ...over,
}) // prettier-ignore

const html = (items: UpcomingMeeting[], total = items.length) =>
  renderToStaticMarkup(<TownComingUpList items={items} total={total} place={PLACE} />)

describe('TownComingUpList', () => {
  it('lists each meeting with its day, time, notice link and Add to calendar', () => {
    const out = html([m()])
    expect(out).toContain('dateTime="2031-04-01"')
    expect(out).toContain('Tuesday, April 1, 2031')
    expect(out).toContain('>Apr<')
    expect(out).toContain('>1<')
    expect(out).toContain('>Tue<')
    expect(out).toContain('6:00 PM')
    expect(out).toContain('City Council Meeting')
    expect(out).toContain('href="https://example.gov/cal"')
    expect(out).toContain('Add to calendar')
  })

  it('says "Time not posted" when the notice gives no time, as the front page does (release review 2026-12-18)', () => {
    expect(html([m({ time: null })])).toContain('Time not posted')
    expect(html([m({ time: null, tentative: true })])).toContain('date expected, not yet posted')
  })

  it('says what each meeting is about, or that its agenda is not posted (#5889)', () => {
    expect(html([m({ agenda_url: 'https://example.gov/a.pdf', agenda_items: ['Rezoning of the old mill'] })])).toMatch(/On the agenda.*Rezoning of the old mill/s)
    expect(html([m({ last_meeting_date: '2031-03-18', last_meeting_items: ['Paving of Mill Road'] })])).toMatch(/Agenda not posted yet.*At its last meeting, Mar 18:.*Paving of Mill Road/s)
    expect(html([m({ canceled: true })])).not.toContain('Agenda not posted yet')
  })

  it('marks a canceled meeting and offers no calendar entry for it', () => {
    const out = html([m({ title: 'CANCELED - City Council Meeting', canceled: true })])
    expect(out).toContain('Canceled')
    expect(out).not.toContain('Add to calendar')
  })

  it('says plainly when none is on record, and never lists a made-up one', () => {
    const out = html([])
    expect(out).toContain(NONE_ON_RECORD('Testville'))
    expect(out).not.toContain('<li')
  })

  it('says how many more are on record', () => {
    expect(html([m()], 104)).toContain('The next 1 of 104 meetings on our records.')
    expect(html([m()], 1)).not.toContain('meetings on our records.')
  })

  it('shows a body only when the title leaves it out, and never "General"', () => {
    expect(bodyLine({ body_name: 'City Council', title: 'City Council Meeting' })).toBeNull()
    expect(bodyLine({ body_name: 'Board of Appeals', title: 'Hearing 12/17' })).toBe('Board of Appeals')
    expect(bodyLine({ body_name: 'General', title: 'One Time Event' })).toBeNull()
  })

  it('reads the date as a calendar day, with no time zone shift', () => {
    expect(meetingDay('2031-01-01')).toBe('Wed, Jan 1')
  })

  it('builds the calendar entry from the meeting and its place', () => {
    const item = asUpcomingItem(m(), PLACE)
    expect(item).toMatchObject({ upcoming_id: 'a'.repeat(32), kind: 'meeting', date: '2031-04-01', state_code: 'AL', jurisdiction_name: 'Testville' })
  })
})

describe('MeetingParticipationCard', () => {
  it('renders in-person, parking, written comment email, notice PDF, and source link', () => {
    const p: MeetingParticipation = {
      meetings_page_url: 'https://www.tuscaloosa.com/meetings',
      meeting_notice_url: 'https://assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295',
      in_person_instructions: 'Citizens can attend meetings in-person to speak. An appointment is not required.',
      venue_address: 'Tuscaloosa City Hall, 2230 7th Street, Tuscaloosa, AL 35401',
      parking_instructions: 'Free visitor parking is provided in the Intermodal Facility.',
      written_comment_accepted: true,
      written_comment_email: 'cityclerk@tuscaloosa.com',
      written_comment_instructions: 'Submit a written comment by emailing cityclerk@tuscaloosa.com.',
      facebook_url: 'https://www.facebook.com/TuscaloosaCity/',
      youtube_url: 'https://www.youtube.com/@TuscaloosaCityAL',
      source_url: 'https://www.tuscaloosa.com/meetings',
      checked_date: '2026-12-20',
    }
    const out = renderToStaticMarkup(<MeetingParticipationCard participation={p} />)
    expect(out).toContain('How to attend or send a written comment')
    expect(out).toContain('During the meeting, in person')
    expect(out).toContain('In advance by written comment')
    expect(out).toContain('href="mailto:cityclerk@tuscaloosa.com"')
    expect(out).toContain('href="https://www.facebook.com/TuscaloosaCity/"')
    expect(out).toContain('href="https://www.youtube.com/@TuscaloosaCityAL"')
    expect(out).toContain('Weekly meeting notice (PDF)')
    expect(out).toContain('Official meeting instructions')
  })
})

describe('the row on a narrow column (#5243)', () => {
  it('puts the buttons under the date and title when they do not fit beside them, and never cuts the title', () => {
    const out = html([m()])
    expect(out).toContain('flex flex-wrap items-center justify-between')
    expect(out).not.toContain('flex-nowrap')
    expect(out).not.toContain('shrink-0 flex-wrap')
    expect(out).not.toContain('truncate')
  })
})

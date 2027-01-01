// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import type { TopicMeeting } from '../../api/topics'
import { bodyName, meetingPost, outcomeBadge, ownPost, plainHeadline, plainMeetingTitle, topicPost, voteText } from './posts'

const meeting: MeetingCard = {
  meeting_id: 5,
  title: 'Regular meeting',
  jurisdiction: 'Testville city',
  city: 'Testville city',
  state_code: 'AL',
  state: 'Alabama',
  date: '2026-01-02',
  decision_count: 1,
  question_count: 0,
  has_decisions: true,
  video_id: 'abcdefghijk',
  analyzed: true,
}

describe('feed posts', () => {
  it('shows a result and a vote only from the record', () => {
    expect(outcomeBadge('approved')).toBe('Approved')
    expect(outcomeBadge('Denied (motion to approve failed)')).toBe('Denied')
    expect(outcomeBadge('Tabled')).toBe('On hold')
    expect(outcomeBadge(null)).toBeNull()
    expect(voteText(5, 0)).toBe('5–0 vote')
    expect(voteText(null, null)).toBeNull()
    expect(voteText(0, 0)).toBeNull()
    expect(voteText(5, null)).toBeNull()
  })

  it('never cuts a long or a mixed result into another one, and gives no badge where there is no result', () => {
    expect(outcomeBadge('Approved in part; denied in part')).toBeNull()
    expect(outcomeBadge('A long account of what was said before the item was sent back to staff')).toBeNull()
    for (const gap of ['Not reached in transcript', 'Not stated', 'Unknown', 'N/A']) expect(outcomeBadge(gap), gap).toBeNull()
  })

  it('reads as a plain sentence, never as a file name', () => {
    expect(plainMeetingTitle('12.22.26 City Council Meeting.mp4')).toBe('City Council Meeting')
    expect(plainMeetingTitle('Zoning_Board_2026-12-01')).toBe('Zoning Board')
    expect(plainMeetingTitle('20261222.mp4')).toBe('')
    expect(plainMeetingTitle('City Council Work Session (December 1, 2026)')).toBe('City Council Work Session')
    expect(plainMeetingTitle('Governing Body Meeting of December 16, 2026')).toBe('Governing Body Meeting')
    expect(plainMeetingTitle('City Council Meeting — December 16, 2026')).toBe('City Council Meeting')
  })

  it('leaves out an address we only know is hidden, and keeps the area of one we can place', () => {
    for (const hidden of ['at (address removed)', 'at an address (not shown)', 'at a home (address not shown)', 'of homes (addresses not shown)', '(address not shown)']) {
      expect(plainHeadline(`Demolition ordered ${hidden}`), hidden).toBe('Demolition ordered')
    }
    const placed = 'Demolition ordered at a home in northeast Springfield near Main St and I-20'
    expect(plainHeadline(placed)).toBe(placed)
  })

  it('names the public body once, without its town', () => {
    expect(bodyName({ title: 'Testville Zoning Board of Adjustment', body_type_label: 'Zoning board' }, 'Testville, AL')).toBe('Zoning Board of Adjustment')
    expect(bodyName({ title: 'Development Authority - Virtual Special Called Meeting', body_type_label: null }, 'Testville, AL')).toBe('Development Authority')
    expect(bodyName({ title: 'December 1, 2026', body_type_label: 'City council' }, 'Testville, AL')).toBe('City council')
  })

  it('carries the topic, the moment, the result and the sentence of the decision the card leads with (#5566)', () => {
    const p = meetingPost({
      ...meeting, jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville',
      lead_decision: { event_decision_id: 'd1', decision_headline: 'Test decision', decision_statement: 'The council approved it.', topic_label: 'Housing and zoning', primary_theme: 'Zoning', start_seconds: 446, outcome: 'Approved', yes: 4, no: 2 },
    })
    expect(p).toMatchObject({
      topic: 'Housing and zoning', sentence: 'The council approved it.', outcome: 'Approved', vote: '4–2 vote',
      startSeconds: 446, meetingUrl: '/meetings/5?t=446', placeUrl: '/jurisdiction/testville_0100001',
    })
  })

  it('says why in the reader’s own list, where the town needs no Follow', () => {
    const p = ownPost(meetingPost({ ...meeting, jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville' }), 'Because you follow Testville')
    expect(p).toMatchObject({ why: 'Because you follow Testville', placeId: null, townName: null })
  })

  it('leads an analyzed meeting with its decision, and invents no timestamp', () => {
    const p = meetingPost({ ...meeting, lead_decision: { event_decision_id: 'd1', decision_headline: 'Test decision' } })
    expect(p).toMatchObject({ headline: 'Test decision', place: 'Testville, AL', sentence: null, topic: null, startSeconds: null, meetingUrl: '/meetings/5', decisionUrl: '/decisions/d1', decisionId: 'd1' })
  })

  it('lets a card follow its town only by the record’s own id (#5479)', () => {
    const withId = meetingPost({ ...meeting, jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville city' })
    expect(withId).toMatchObject({ placeId: 'testville_0100001', townName: 'Testville', stateCode: 'AL' })
    // No id on the record: nothing to follow, and the name is never used to find one.
    expect(meetingPost(meeting)).toMatchObject({ placeId: null, townName: null })
    expect(meetingPost({ ...meeting, jurisdiction_id: null, jurisdiction_place_name: 'Testville' })).toMatchObject({ placeId: null, townName: null })
    // An id with no place name behind it is not followed either: the button could not say what it follows.
    expect(meetingPost({ ...meeting, jurisdiction_id: 'testville_0100001' })).toMatchObject({ placeId: null, townName: null })
  })

  it('names the place its link opens, in the place table’s words (#5566)', () => {
    // A recording's channel wrote "municipal", or no town at all: the card once said "municipal, AL", or only "AL".
    for (const city of ['municipal', '', 'South Testville']) {
      const p = meetingPost({ ...meeting, city, jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville city' })
      expect(p).toMatchObject({ place: 'Testville, AL', placeUrl: '/jurisdiction/testville_0100001', townName: 'Testville' })
    }
    // Without a place the API vouches for, the record's own words stand.
    expect(meetingPost({ ...meeting, city: 'Othertown', jurisdiction_id: null })).toMatchObject({ place: 'Othertown, AL', placeUrl: null })
  })

  it('says the public body once, without the title’s punctuation (#5566)', () => {
    expect(bodyName({ title: '12.22.26 City Council - Regular Meeting', body_type_label: 'City council' }, 'Testville, AL')).toBe('City Council')
    const p = meetingPost({ ...meeting, title: 'Drainage Board', lead_decision: null, body_type_label: 'Board' })
    expect(p).toMatchObject({ headline: 'Drainage Board', body: null })
  })

  it('lists a followed topic’s meeting only with the passage that matched', () => {
    const t = { video_id: 'abcdefghijk', excerpt: null, start_seconds: 90 } as TopicMeeting
    expect(topicPost(t, 'Data centers')).toBeNull()
    expect(topicPost({ ...t, excerpt: 'a <mark>data center</mark>' }, 'Data centers')).toMatchObject({
      excerptLabel: 'Data centers',
      why: 'Because you follow Data centers',
      startSeconds: 90,
      meetingUrl: '/meetings/video/abcdefghijk?t=90',
    })
  })
})

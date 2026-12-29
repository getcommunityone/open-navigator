// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import type { TopicMeeting } from '../../api/topics'
import { meetingPost, outcomeChip, topicPost } from './posts'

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
  it('shows an outcome only from the record', () => {
    expect(outcomeChip('Approved', 5, 0)).toBe('Approved 5–0')
    expect(outcomeChip(null, null, null)).toBeNull()
    expect(outcomeChip(null, 0, 0)).toBeNull()
  })

  it('leads an analyzed meeting with its decision, and invents no timestamp', () => {
    const p = meetingPost({ ...meeting, lead_decision: { event_decision_id: 'd1', decision_headline: 'Test decision' } })
    expect(p).toMatchObject({ headline: 'Test decision', place: 'Testville, AL', summary: null, startSeconds: null, meetingUrl: '/meetings/5', decisionUrl: '/decisions/d1', decisionId: 'd1' })
  })

  it('lets a card follow its town only by the record’s own id (#5479)', () => {
    const withId = meetingPost({ ...meeting, jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville city' })
    expect(withId).toMatchObject({ placeId: 'testville_0100001', townName: 'Testville', stateCode: 'AL' })
    // No id on the record: nothing to follow, and the name is never used to find one.
    expect(meetingPost(meeting)).toMatchObject({ placeId: null, townName: null })
    expect(meetingPost({ ...meeting, jurisdiction_id: null, jurisdiction_place_name: 'Testville' })).toMatchObject({ placeId: null, townName: null })
    // An id with no place name behind it is not followed either: the button could not say what it follows.
    expect(meetingPost({ ...meeting, jurisdiction_id: 'testville_0100001' })).toMatchObject({ placeId: null, townName: null })
    // The button names the place followed, not the card's wording.
    const other = meetingPost({ ...meeting, city: 'South Testville', jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville' })
    expect(other).toMatchObject({ place: 'South Testville, AL', townName: 'Testville' })
  })

  it('lists a followed topic’s meeting only with the passage that matched', () => {
    const t = { video_id: 'abcdefghijk', excerpt: null, start_seconds: 90 } as TopicMeeting
    expect(topicPost(t, 'Data centers')).toBeNull()
    expect(topicPost({ ...t, excerpt: 'a <mark>data center</mark>' }, 'Data centers')).toMatchObject({
      excerptLabel: 'Data centers',
      startSeconds: 90,
      meetingUrl: '/meetings/video/abcdefghijk?t=90',
    })
  })
})

import { describe, expect, it } from 'vitest'
import { meetingConversion } from './analytics'

describe('add-to-calendar conversions by meeting kind (#2325)', () => {
  it('one add and one on-behalf share event per kind', () => {
    expect(meetingConversion('meeting')).toEqual({ add: 'add_local_gov_meeting', share: 'share_local_gov_meeting' })
    expect(meetingConversion('hearing')).toEqual({ add: 'add_public_hearing', share: 'share_public_hearing' })
    expect(meetingConversion('deadline')).toEqual({ add: 'add_comment_deadline', share: 'share_comment_deadline' })
    expect(meetingConversion('bill_action')).toEqual({ add: 'add_state_bill_action', share: 'share_state_bill_action' })
    expect(meetingConversion('conference')).toEqual({ add: 'add_conference', share: 'share_conference' })
  })

  it('a nonprofit event is a shelter meeting only when a shelter or housing resource holds it', () => {
    expect(meetingConversion('event')).toEqual({ add: 'add_nonprofit_event', share: 'share_nonprofit_event' })
    expect(meetingConversion('event', true)).toEqual({ add: 'add_local_shelter_meeting', share: 'share_local_shelter_meeting' })
    expect(meetingConversion('meeting', true)).toEqual({ add: 'add_local_gov_meeting', share: 'share_local_gov_meeting' })
  })
})

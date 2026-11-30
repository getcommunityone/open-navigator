import { describe, expect, it } from 'vitest'
import { billPath, meetingLinkTarget, sourceLabel } from './meetingBillLinks'

describe('meeting bill links (#1072)', () => {
  it('links a bill page by its bill_uid', () => {
    expect(billPath('e20417e8fa2656bc55d99b5f4d58c8a9')).toBe('/bill/e20417e8fa2656bc55d99b5f4d58c8a9')
  })

  it('opens an analyzed meeting on our page at the moment', () => {
    expect(meetingLinkTarget({ event_meeting_id: 4008, start_seconds: 119.5, url: 'https://youtube.com/x' })).toEqual({
      internal: true,
      href: '/meetings/4008?t=119',
    })
  })

  it('falls back to the source when the meeting is not analyzed', () => {
    const url = 'https://www.youtube.com/watch?v=sVOzLfXq0ro&t=1166s'
    expect(meetingLinkTarget({ event_meeting_id: null, start_seconds: 1166.4, url })).toEqual({ internal: false, href: url })
  })

  it('opens a decision link in the app', () => {
    expect(meetingLinkTarget({ event_meeting_id: null, start_seconds: null, url: '/decisions/abc' })).toEqual({
      internal: true,
      href: '/decisions/abc',
    })
  })

  it('says where the number was found', () => {
    expect(sourceLabel({ match_method: 'transcript', start_seconds: 1166.4 })).toBe('Said in the meeting at 19:26')
    expect(sourceLabel({ match_method: 'transcript', start_seconds: null })).toBe('Said in the meeting')
    expect(sourceLabel({ match_method: 'agenda', start_seconds: null })).toBe('On the agenda')
    expect(sourceLabel({ match_method: 'other', start_seconds: null })).toBe('In the meeting record')
  })
})

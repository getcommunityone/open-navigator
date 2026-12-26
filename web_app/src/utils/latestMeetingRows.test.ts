// Test-only meetings: nothing here is served.
import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../api/meetings'
import { latestMeetingRows, meetingNameKey } from './latestMeetingRows'

const m = (title: string, date: string | null): MeetingCard => ({ title, date }) as MeetingCard

describe('latestMeetingRows (#5402)', () => {
  it('reads two listings of one meeting as one name', () => {
    expect(meetingNameKey('Zoning Board of Adjustment – Dec 16, 2026')).toBe(meetingNameKey('Zoning Board of Adjustment Meeting'))
  })

  it('lists a meeting once, and keeps different boards and different days apart', () => {
    const rows = latestMeetingRows([
      m('City Council Meeting', '2026-12-15'),
      m('City Council', '2026-12-15'),
      m('Finance Committee', '2026-12-15'),
      m('City Council', '2026-12-08'),
    ])
    expect(rows.map((r) => [r.meeting.title, r.meeting.date])).toEqual([
      ['City Council Meeting', '2026-12-15'],
      ['Finance Committee', '2026-12-15'],
      ['City Council', '2026-12-08'],
    ])
  })

  it('stops at the number asked for', () => {
    expect(latestMeetingRows([m('A board', '2026-12-03'), m('B board', '2026-12-02'), m('C board', '2026-12-01')], 2)).toHaveLength(2)
  })
})

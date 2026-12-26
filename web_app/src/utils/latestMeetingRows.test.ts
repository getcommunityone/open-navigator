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

describe('latestMeetingRows keeps real meetings apart', () => {
  const rec = (title: string, video_id: string) => ({ title, date: '2026-12-15', video_id }) as MeetingCard
  const agenda = { title: 'Agenda', date: '2026-12-15', source: 'platform' } as MeetingCard

  it('never merges two recordings, or two districts', () => {
    expect(latestMeetingRows([rec('City Council', 'a'), rec('City Council', 'b')])).toHaveLength(2)
    expect(meetingNameKey('District 1 Town Hall')).not.toBe(meetingNameKey('District 2 Town Hall'))
  })

  it('folds a bare agenda into the one named meeting of its day, and keeps it when there are two', () => {
    const one = latestMeetingRows([agenda, rec('City Council', 'a')])
    expect(one).toHaveLength(1)
    expect(one[0]!.records).toBe(agenda)
    expect(latestMeetingRows([agenda, rec('City Council', 'a'), rec('Planning Board', 'b')])).toHaveLength(3)
  })
})

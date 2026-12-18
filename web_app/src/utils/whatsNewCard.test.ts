import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../api/meetings'
import { NOT_ANALYZED, meetingHref, meetingToCard } from './whatsNewCard'

// #2095: the What's New card. Test stand-ins, not warehouse rows.
const base = { title: 'Streaming LIVE: Board Meeting | 11-24-2026', city: 'Aurora', state_code: 'IL', video_id: 'abc', decision_count: 0, question_count: 0 } as unknown as MeetingCard

describe('meetingToCard', () => {
  it('shows the light AI summary, labelled, when there is no full analysis', () => {
    const c = meetingToCard({ ...base, analyzed: false, headline_title: 'Board hears objection to nomination papers', headline_summary: 'The board reviewed signatures.' } as MeetingCard)
    expect(c.headline).toBe('Board hears objection to nomination papers')
    expect(c.description).toBe('The board reviewed signatures.')
    expect(c.status).toBe('AI summary')
    expect(c.status).not.toBe(NOT_ANALYZED)
  })
  it('still says not yet analyzed without a summary', () => {
    const c = meetingToCard({ ...base, analyzed: false } as MeetingCard)
    expect(c.headline).toBe(base.title)
    expect(c.status).toBe(NOT_ANALYZED)
    // #4566: plain words, not "analyzed".
    expect(NOT_ANALYZED).toBe('Not read yet')
  })
  it('leaves an analyzed meeting unchanged, even with a summary', () => {
    const c = meetingToCard({ ...base, analyzed: true, meeting_id: 7, headline_title: 'X', headline_summary: 'Y' } as unknown as MeetingCard)
    expect(c.headline).toBe(base.title)
    expect(c.status).toBeUndefined()
  })
})

// #4605: a meeting read from a meeting platform. Test stand-ins, not warehouse rows.
const platform = {
  ...base, title: 'Committee on Finance', video_id: null, analyzed: false, meeting_id: null, source: 'platform',
  platform_meeting_id: 'p1', platform: 'legistar', platform_label: 'Legistar', record_label: 'Agenda and minutes',
  source_url: 'https://example.legistar.com/MeetingDetail.aspx?ID=1',
} as unknown as MeetingCard

describe('platform meeting cards (#4605)', () => {
  it('is labelled by its records, never as not yet analyzed', () => {
    const c = meetingToCard(platform)
    expect(c.status).toBe('Agenda and minutes')
    expect(c.status).not.toBe(NOT_ANALYZED)
    expect(c.stats).toEqual([])
    expect(c.description).toBe("Posted on the government's Legistar page")
  })
  it('opens its source page on the platform', () => {
    expect(meetingHref(platform)).toBe('https://example.legistar.com/MeetingDetail.aspx?ID=1')
    expect(meetingToCard(platform).url).toBe('https://example.legistar.com/MeetingDetail.aspx?ID=1')
  })
  it("names the government's own website plainly", () => {
    const c = meetingToCard({ ...platform, platform: 'own_website', platform_label: 'own website' } as unknown as MeetingCard)
    expect(c.description).toBe("Posted on the government's own website")
  })
  it('uses the record label as the headline when the platform gives no title', () => {
    const c = meetingToCard({ ...platform, title: null, record_label: 'Agenda' } as unknown as MeetingCard)
    expect(c.headline).toBe('Agenda')
  })
})

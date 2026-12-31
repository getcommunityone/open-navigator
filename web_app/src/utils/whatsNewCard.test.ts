import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../api/meetings'
import { NOT_ANALYZED, meetingHref, meetingToCard, recordsLink } from './whatsNewCard'

// #2095: the What's New card. Test stand-ins, not warehouse rows.
const base = { title: 'Streaming LIVE: Board Meeting | 11-24-2026', city: 'Aurora', state_code: 'IL', video_id: 'abc', decision_count: 0, question_count: 0 } as unknown as MeetingCard

describe('meetingToCard', () => {
  it('shows the light summary, labelled, when there is no full analysis', () => {
    const c = meetingToCard({ ...base, analyzed: false, headline_title: 'Board hears objection to nomination papers', headline_summary: 'The board reviewed signatures.' } as MeetingCard)
    expect(c.headline).toBe('Board hears objection to nomination papers')
    expect(c.description).toBe('The board reviewed signatures.')
    expect(c.status).toBe('Summary')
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
  it('opens our own page when the recording is on Vimeo (#5915)', () => {
    expect(meetingHref({ ...platform, platform: 'vimeo', video_url: 'https://vimeo.com/123' } as unknown as MeetingCard)).toBe('/meetings/platform/p1')
  })
  it('links the records, never the recording or our own page (#5915)', () => {
    const vimeo = { ...platform, platform: 'vimeo', source_url: 'https://vimeo.com/123', video_url: 'https://vimeo.com/123' } as unknown as MeetingCard
    expect(recordsLink(platform)).toBe('https://example.legistar.com/MeetingDetail.aspx?ID=1')
    expect(recordsLink(vimeo)).toBeNull()
    expect(recordsLink({ ...vimeo, agenda_url: 'https://example.gov/a.pdf' } as MeetingCard)).toBe('https://example.gov/a.pdf')
    expect(recordsLink(null)).toBeNull()
  })
  it("names the government's own website plainly", () => {
    const c = meetingToCard({ ...platform, platform: 'own_website', platform_label: 'own website' } as unknown as MeetingCard)
    expect(c.description).toBe("Posted on the government's own website")
  })
  it('says "Public meeting" when the platform names only the file', () => {
    for (const title of [null, 'Agenda', 'Agenda and minutes']) {
      const c = meetingToCard({ ...platform, title, record_label: 'Agenda' } as unknown as MeetingCard)
      expect(c.headline).toBe('Public meeting')
      expect(c.status).toBe('Agenda')
    }
  })
  it("says what is on the agenda, in place of where it was posted (#5814)", () => {
    const c = meetingToCard({ ...platform, agenda_items: ['Rezoning of the old mill', '2027 paving contract'] } as unknown as MeetingCard)
    expect(c.description).toBe('On the agenda: Rezoning of the old mill; 2027 paving contract')
    expect(meetingToCard({ ...platform, agenda_items: [] } as unknown as MeetingCard).description).toMatch(/^Posted on/)
  })
})

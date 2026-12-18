import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../api/meetings'
import { NOT_ANALYZED, meetingToCard } from './whatsNewCard'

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

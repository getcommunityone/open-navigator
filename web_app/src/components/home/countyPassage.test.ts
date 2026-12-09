import { describe, expect, it, vi } from 'vitest'
import { bestPassage, countyPlaceNames, loadCountyPassage } from './countyPassage'
import type { TopicMeeting } from '../../api/topics'

const m = (o: Partial<TopicMeeting>): TopicMeeting => ({
  video_id: 'v',
  title: null,
  date: null,
  state_code: 'AL',
  state: 'Alabama',
  city: null,
  jurisdiction_name: null,
  video_url: null,
  excerpt: 'a <mark>data center</mark> here',
  n_keyword_hits: 1,
  ...o,
})

describe('the county passage (#2593)', () => {
  it('picks a meeting where the public took a side, then a named person, then the newest', () => {
    const passing = m({ video_id: 'a', date: '2026-06-01', in_passing: true })
    const named = m({ video_id: 'b', date: '2025-01-01', speaker_display_name: 'Rob D.' })
    const sided = m({ video_id: 'c', date: '2024-01-01', public_stance: 'against' })
    expect(bestPassage([passing, named, sided])?.video_id).toBe('c')
    expect(bestPassage([passing, named])?.video_id).toBe('b')
    expect(bestPassage([m({ video_id: 'old', date: '2024-01-01' }), m({ video_id: 'new', date: '2026-01-01' })])?.video_id).toBe('new')
  })

  // #2727: an equally ranked passage that starts at the quote beats one that would play from 0:00, even when older.
  it('prefers the passage with a start time when two rank the same', () => {
    const untimed = m({ video_id: 'new', date: '2026-01-01' })
    const timed = m({ video_id: 'old', date: '2024-01-01', start_seconds: 61 })
    expect(bestPassage([untimed, timed])?.video_id).toBe('old')
    // ...but never over a better-ranked untimed one
    expect(bestPassage([timed, m({ video_id: 'sided', public_stance: 'against' })])?.video_id).toBe('sided')
  })

  it('never picks a meeting without a passage, and says null when there is none', () => {
    expect(bestPassage([m({ excerpt: null }), m({ excerpt: '  ' })])).toBeNull()
    expect(bestPassage([])).toBeNull()
  })

  it('asks for the county’s places, most meetings first, at most four, each name once', () => {
    const names = countyPlaceNames([
      { jurisdiction_name: 'Scottsboro', meetings: 5 },
      { jurisdiction_name: 'Jackson County', meetings: 9 },
      { jurisdiction_name: 'Scottsboro', meetings: 1 },
      { jurisdiction_name: 'A', meetings: 1 },
      { jurisdiction_name: 'B', meetings: 1 },
      { jurisdiction_name: 'C', meetings: 1 },
      { jurisdiction_name: null, meetings: 20 },
    ])
    expect(names).toEqual(['Jackson County', 'Scottsboro', 'A', 'B'])
  })

  it('loads one top passage per place, scoped to the state, and keeps the best', async () => {
    const fetcher = vi.fn(async (_id: number, p?: { city?: string }) => ({
      topic_id: 1,
      total: 1,
      items: [p?.city === 'Scottsboro' ? m({ video_id: 's', public_stance: 'for' }) : m({ video_id: 'j' })],
    }))
    const got = await loadCountyPassage(7, 'AL', ['Jackson County', 'Scottsboro'], { side: 'public', proposition: 'all' }, fetcher)
    expect(got?.video_id).toBe('s')
    expect(fetcher).toHaveBeenCalledWith(7, { state: 'AL', city: 'Jackson County', limit: 1, sort: 'people', side: 'public', proposition: 'all' })
    expect(await loadCountyPassage(7, 'AL', [], {}, fetcher)).toBeNull()
  })

  it('a place that fails does not hide another place’s passage', async () => {
    const fetcher = vi.fn(async (_id: number, p?: { city?: string }) => {
      if (p?.city === 'X') throw new Error('503')
      return { topic_id: 1, total: 1, items: [m({ video_id: 'y' })] }
    })
    expect((await loadCountyPassage(7, 'AL', ['X', 'Y'], {}, fetcher))?.video_id).toBe('y')
  })
})

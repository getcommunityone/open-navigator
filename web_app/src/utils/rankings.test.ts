import { describe, expect, it } from 'vitest'
import { assignLanes, evidenceHref, summarize, takeaway } from './rankings'
import type { RankingPlace } from '../api/rankings'

// Test-only fixtures: nothing here is served by the app.
const place = (over: Partial<RankingPlace>): RankingPlace => ({
  jurisdiction_id: 1, jurisdiction_name: 'Testville', state_code: 'AL', size_band: 'mid', population: 60000,
  speakers_for: 4, speakers_against: 14, meetings: 3, against_share: 0.78, shrunk_against_share: 0.7, is_ranked: true,
  band_rank: 1, band_ranked_count: 2, officials_side: null, last_meeting_date: '2026-05-01', ...over,
})

describe('takeaway', () => {
  it('says against / for / split / none from real counts', () => {
    expect(takeaway('Data centers', 31, 23, 8, 1200)).toBe('In 23 of 31 ranked places, most public speakers on data centers spoke against it (1,200 speakers in all)')
    expect(takeaway('Short-term rentals', 10, 3, 7, 90)).toBe('In 7 of 10 ranked places, most public speakers on short-term rentals spoke for it (90 speakers in all)')
    expect(takeaway('Data centers', 10, 5, 5, 80)).toBe('Of 10 ranked places, most public speakers on data centers spoke against it in 5 and for it in 5 (80 speakers in all)')
    expect(takeaway('Data centers', 23, 23, 0, 781)).toBe('In all 23 ranked places, most public speakers on data centers spoke against it (781 speakers in all)')
    expect(takeaway('Guns', 1, 0, 1, 1)).toBe('In the one ranked place, most public speakers on guns spoke for it (1 speaker in all)')
    expect(takeaway('Data centers', 0, 0, 0, 0)).toBe('Too few speakers to rank any place yet on data centers')
  })
  it('keeps names with their own capitals', () => {
    expect(takeaway('ICE detainers', 4, 3, 1, 20)).toContain('speakers on ICE detainers')
  })
  it('never gives a verdict for a place (#4493, #4566)', () => {
    for (const [r, a, f] of [[31, 23, 8], [10, 3, 7], [10, 5, 5], [23, 23, 0], [1, 0, 1]]) {
      expect(takeaway('Data centers', r, a, f, 50)).not.toMatch(/leaned|split on|discussed/)
    }
  })
})

describe('summarize and helpers', () => {
  it('counts leaning among ranked places only and takes their median', () => {
    const s = summarize([
      place({ shrunk_against_share: 0.7 }), place({ shrunk_against_share: 0.3, against_share: 0.25 }), place({ shrunk_against_share: 0.6 }),
      place({ is_ranked: false, shrunk_against_share: 0.99 }),
    ])
    expect(s).toEqual({ ranked: 3, against: 2, for: 1, speakers: 54, medianShrunk: 0.6 })
  })
  it('counts a place on a side only when its raw and shrunk shares agree (#4566)', () => {
    const s = summarize([
      place({ shrunk_against_share: 0.55, against_share: 0.45 }),
      place({ shrunk_against_share: 0.45, against_share: 0.55 }),
      place({ shrunk_against_share: 0.7, against_share: 0.8 }),
      place({ shrunk_against_share: 0.3, against_share: 0.2 }),
    ])
    expect([s.against, s.for]).toEqual([1, 1])
  })
  it('spreads close dots into lanes', () => {
    const lanes = assignLanes([0.5, 0.51, 0.52, 0.9])
    expect(new Set(lanes.slice(0, 3)).size).toBe(3)
  })
  it('links to Browse Topics scoped to the place', () => {
    expect(evidenceHref(7, place({ jurisdiction_name: 'Tuscaloosa' }))).toBe('/browse-topics?topic_id=7&state=AL&city=Tuscaloosa')
  })
})

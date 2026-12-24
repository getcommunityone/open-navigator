import { describe, expect, it } from 'vitest'
import type { RankingPlace } from '../../api/rankings'
import { topPlaces } from './TopPlaces'

const place = (name: string, forN: number, againstN: number, ranked = true): RankingPlace => ({
  jurisdiction_id: name, jurisdiction_name: name, state_code: 'AL', size_band: 'small', population: null,
  speakers_for: forN, speakers_against: againstN, meetings: 2,
  against_share: againstN / (forN + againstN), shrunk_against_share: (againstN + 5) / (forN + againstN + 10),
  is_ranked: ranked, band_rank: null, band_ranked_count: null, officials_side: null, last_meeting_date: null,
})

describe('topPlaces', () => {
  it('lists each side strongest first, five at most, and leaves out unranked places', () => {
    const many = [1, 2, 3, 4, 5, 6].map((i) => place(`a${i}`, i, 40))
    const top = topPlaces([...many, place('thin', 0, 3, false), place('yes', 30, 2), place('even', 10, 10)])
    expect(top.against.map((p) => p.jurisdiction_name)).toEqual(['a1', 'a2', 'a3', 'a4', 'a5'])
    expect(top.for.map((p) => p.jurisdiction_name)).toEqual(['yes'])
  })
})

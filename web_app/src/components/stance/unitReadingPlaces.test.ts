import { describe, expect, it } from 'vitest'
import type { DataCenterUnitReadingsResponse, UnitReadingCounts } from '../../api/dataCenters'
import { hasUnitReadings, placedUnclearComments, unitReadingCountsLine, unitReadingLeftOutLine, unitReadingPlaces, unitReadingSummaryLine, unplacedDiscussionMeetings } from './unitReadingPlaces'

const zero: UnitReadingCounts = {
  discussion_meetings: 0, discussion_meetings_youtube: 0, discussion_meetings_openpublica: 0, meetings_unclear: 0, meetings_with_public_comment: 0,
  public_comments: 0, comments_for: 0, comments_against: 0, comments_question: 0, comments_neutral: 0, comments_unclear: 0, public_questions: 0,
  passages_role_unknown_or_official: 0, summary_comments: 0, summary_for: 0, summary_against: 0, summary_neutral: 0, summary_unclear: 0,
}
const counts = (c: Partial<UnitReadingCounts>): UnitReadingCounts => ({ ...zero, ...c })

const response = (over: Partial<DataCenterUnitReadingsResponse> = {}): DataCenterUnitReadingsResponse => ({
  state_code: 'XX',
  available: true,
  totals: counts({ discussion_meetings: 3, public_comments: 6, comments_for: 1, comments_against: 2, comments_question: 1, comments_neutral: 1, comments_unclear: 1 }),
  by_place: [
    { ...counts({ discussion_meetings: 2, public_comments: 6, comments_for: 1, comments_against: 2, comments_question: 1, comments_neutral: 1, comments_unclear: 1 }), jurisdiction_id: 'town_a', jurisdiction_name: 'Town A', jurisdiction_type: 'city', geoid: '9900001', county_geoid: '99001', latitude: 1, longitude: 2 },
    { ...counts({ discussion_meetings: 1 }), jurisdiction_id: 'county_b', jurisdiction_name: 'County B', jurisdiction_type: 'county', geoid: '99003', county_geoid: '99003' },
  ],
  ...over,
})

describe('unitReadingPlaces (#3006)', () => {
  it('is null when the state has no unit readings, so the map keeps what it drew', () => {
    expect(unitReadingPlaces(null)).toBeNull()
    expect(unitReadingPlaces(response({ available: false, by_place: [] }))).toBeNull()
    expect(unitReadingPlaces(response({ by_place: [] }))).toBeNull()
    expect(hasUnitReadings(response())).toBe(true)
  })

  it('shades by meetings and colours by public comments, never mixing the two', () => {
    const [a, b] = unitReadingPlaces(response())!
    expect(a.meetings).toBe(2)
    expect([a.speakers_for, a.speakers_against, a.speakers_question, a.speakers_neutral]).toEqual([1, 2, 1, 1])
    expect(a.county_geoid).toBe('99001')
    expect(b.meetings).toBe(1)
    expect([b.speakers_for, b.speakers_against, b.speakers_question, b.speakers_neutral]).toEqual([0, 0, 0, 0])
    expect(a.lean_meetings).toBe(0)
  })

  it('counts the comments with no clear side over the placed meetings only, as the map\'s share does', () => {
    // Two more unclear comments belong to a meeting that matches no county: they are in the totals, not on the map.
    const withUnplaced = response({
      totals: counts({ discussion_meetings: 4, public_comments: 8, comments_for: 1, comments_against: 2, comments_question: 1, comments_neutral: 1, comments_unclear: 3 }),
      unplaced: counts({ discussion_meetings: 1, public_comments: 2, comments_unclear: 2 }),
    })
    expect(placedUnclearComments(withUnplaced)).toBe(1)
    expect(placedUnclearComments(response({ available: false, by_place: [] }))).toBe(0)
    expect(placedUnclearComments(null)).toBe(0)
  })

  it('gives a comment with no clear side no colour', () => {
    const [a] = unitReadingPlaces(response())!
    expect(a.speakers_for + a.speakers_against + a.speakers_question + a.speakers_neutral).toBe(5)
  })
})

describe('the lines under the map (#3006)', () => {
  it('says meetings and public comments as two separate counts', () => {
    expect(unitReadingCountsLine(response().totals)).toBe(
      '3 meetings where data centers came up. 6 public comments: 2 against, 1 for, 1 asked a question, 1 raised concerns or took no position, 1 with no clear side.',
    )
  })

  it('names only the groups that have comments, and says when there is none', () => {
    expect(unitReadingCountsLine(counts({ discussion_meetings: 1, public_comments: 1, comments_against: 1 }))).toBe('1 meeting where data centers came up. 1 public comment: 1 against.')
    expect(unitReadingCountsLine(counts({ discussion_meetings: 2 }))).toBe('2 meetings where data centers came up. No public comment about them is on record.')
    expect(unitReadingCountsLine(counts({}))).toBeNull()
    // #3036: the period the counts cover is said with them; all time (null) is left unsaid.
    expect(unitReadingCountsLine(counts({ discussion_meetings: 2 }), undefined, 'the past 3 months')).toBe('2 meetings where data centers came up in the past 3 months. No public comment about them is on record.')
    expect(unitReadingCountsLine(counts({ discussion_meetings: 1, public_comments: 1, comments_against: 1 }), undefined, 'the past year')).toBe('1 meeting where data centers came up in the past year. 1 public comment: 1 against.')
    expect(unitReadingCountsLine(null)).toBeNull()
  })

  it("keeps Open Publica's AI summary on its own line", () => {
    expect(unitReadingSummaryLine(counts({ summary_comments: 4, summary_against: 3 }))).toBe(
      'Reported in Open Publica’s AI summary: 4 comments (3 against). These are counted separately, not added to the public comments above.',
    )
    expect(unitReadingSummaryLine(counts({}))).toBeNull()
  })

  it('says the meetings it could not confirm, and leaves the unplaced ones to the map\'s own note', () => {
    expect(unitReadingLeftOutLine(response())).toBeNull()
    const r = response({ totals: counts({ discussion_meetings: 3, meetings_unclear: 2 }), unplaced: counts({ discussion_meetings: 1 }) })
    expect(unplacedDiscussionMeetings(r)).toBe(1)
    expect(unitReadingLeftOutLine(r)).toBe('2 more meetings used the words, but we could not confirm they were about data centers, so they are not counted.')
    expect(unitReadingLeftOutLine(response({ totals: counts({ discussion_meetings: 3, meetings_unclear: 1 }) }))).toBe(
      '1 more meeting used the words, but we could not confirm it was about data centers, so it is not counted.',
    )
  })
})

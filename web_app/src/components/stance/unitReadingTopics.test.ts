import { describe, expect, it } from 'vitest'
import type { DataCenterUnitReadingsResponse, UnitReadingCounts } from '../../api/dataCenters'
import { unitReadingCountsLine, unitReadingLeftOutLine } from './unitReadingPlaces'
import { UNIT_READING_TOPICS, unitReadingWords } from './unitReadingTopics'

const counts = (over: Partial<UnitReadingCounts>): UnitReadingCounts =>
  ({
    discussion_meetings: 0,
    discussion_meetings_youtube: 0,
    discussion_meetings_openpublica: 0,
    meetings_unclear: 0,
    meetings_with_public_comment: 0,
    public_comments: 0,
    comments_for: 0,
    comments_against: 0,
    comments_question: 0,
    comments_neutral: 0,
    comments_unclear: 0,
    public_questions: 0,
    passages_role_unknown_or_official: 0,
    summary_comments: 0,
    summary_for: 0,
    summary_against: 0,
    summary_neutral: 0,
    summary_unclear: 0,
    ...over,
  }) as UnitReadingCounts

describe('unit reading topic words (#3025)', () => {
  it('covers the seven topics the unit readings are asked about, and no other', () => {
    // The same slugs as llm.typesafe.unit_reading: data-centers (QUESTIONS) plus TOPICS.
    expect(Object.keys(UNIT_READING_TOPICS).sort()).toEqual([
      'access-to-health-care',
      'data-centers',
      'homelessness-and-shelters',
      'jobs-and-workforce',
      'license-plate-readers',
      'short-term-rentals',
      'traffic-safety',
    ])
    expect(unitReadingWords('pickleball')).toBeNull()
    expect(unitReadingWords(undefined)).toBeNull()
  })

  it('says what for and against mean on every topic but data centers, whose words already say it', () => {
    for (const [slug, w] of Object.entries(UNIT_READING_TOPICS)) {
      if (slug === 'data-centers') expect(w.sidesMean).toBeUndefined()
      else expect(w.sidesMean).toMatch(/^For = .+ Against = .+/)
    }
  })

  it('names the topic in the counts line, and keeps the data center words when no topic is given', () => {
    const t = counts({ discussion_meetings: 12, public_comments: 5, comments_for: 3, comments_against: 1, comments_unclear: 1 })
    expect(unitReadingCountsLine(t)).toBe('12 meetings where data centers came up. 5 public comments: 1 against, 3 for, 1 with no clear side.')
    expect(unitReadingCountsLine(t, UNIT_READING_TOPICS['traffic-safety'])).toBe(
      '12 meetings where street safety came up. 5 public comments: 1 against, 3 for, 1 with no clear side.',
    )
    const none = counts({ discussion_meetings: 2 })
    expect(unitReadingCountsLine(none, UNIT_READING_TOPICS['access-to-health-care'])).toBe(
      '2 meetings where access to health care came up. No public comment about it is on record.',
    )
    expect(unitReadingCountsLine(none, UNIT_READING_TOPICS['short-term-rentals'])).toBe(
      '2 meetings where short-term rentals came up. No public comment about them is on record.',
    )
  })

  it('names the topic in the left-out line', () => {
    const data = { available: true, totals: counts({ discussion_meetings: 1, meetings_unclear: 3 }), by_place: [] } as DataCenterUnitReadingsResponse
    expect(unitReadingLeftOutLine(data, UNIT_READING_TOPICS['license-plate-readers'])).toBe(
      '3 more meetings used the words, but we could not confirm they were about license plate readers, so they are not counted.',
    )
  })
})

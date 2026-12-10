import { describe, expect, it } from 'vitest'
import { commentPlaces, placesHaveSides } from './positionPlaces'

describe('commentPlaces (#2961)', () => {
  const rows = [
    { jurisdiction_id: 'a', lean_meetings: 3, silent_meetings: 3, speakers_for: 0, speakers_against: 0, speakers_question: 0, speakers_neutral: 0, comments_for: 2, comments_against: 5, comments_question: 4, comments_neutral: 1 },
    { jurisdiction_id: 'b', lean_meetings: 0, silent_meetings: 0, speakers_for: 0, speakers_against: 0, speakers_question: 0, speakers_neutral: 0, comments_for: 0, comments_against: 0, comments_question: 0, comments_neutral: 0 },
  ]

  it("carries each place's public comments as for, against, question and no side", () => {
    const [a, b] = commentPlaces(rows)
    expect([a.speakers_for, a.speakers_against, a.speakers_question, a.speakers_neutral]).toEqual([2, 5, 4, 1])
    expect(a.lean_meetings).toBe(0)
    expect(a.silent_meetings).toBe(0)
    expect([b.speakers_for, b.speakers_against, b.speakers_question, b.speakers_neutral]).toEqual([0, 0, 0, 0])
  })

  it('has sides only where someone took one', () => {
    expect(placesHaveSides(commentPlaces(rows))).toBe(true)
    expect(placesHaveSides(commentPlaces([{ jurisdiction_id: 'c', comments_question: 3, comments_neutral: 2 }]))).toBe(false)
  })
})

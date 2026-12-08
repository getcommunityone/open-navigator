import { describe, expect, it } from 'vitest'
import { handCountSentence } from './clauses'
import { heroPoints } from './heroPoints'

// Test-only counts: nothing here is served by the app.
describe('handCountSentence never states a zero side (#1134, #1165)', () => {
  it('drops zero for, zero against, and leads with the larger side', () => {
    expect(handCountSentence({ for: 0, against: 11, question: 1 }, ' in Arizona')).toBe('12 speakers counted by hand in Arizona: 11 against.')
    expect(handCountSentence({ for: 4, against: 0 }, '')).toBe('4 speakers counted by hand: 4 for.')
    expect(handCountSentence({ for: 2, against: 1, question: 0 }, '')).toBe('3 speakers counted by hand: 2 for and 1 against.')
    expect(handCountSentence({ for: 1 }, '')).toBe('1 speaker counted by hand: 1 for.')
  })
  it('says only the count when no one took a side, and nothing when all are zero or missing', () => {
    expect(handCountSentence({ question: 2, neutral: 1 }, '')).toBe('3 speakers counted by hand.')
    expect(handCountSentence({ for: 0, against: 0, question: 0, neutral: 0 }, '')).toBeNull()
    expect(handCountSentence(null, '')).toBeNull()
  })
  it('groups thousands', () => {
    expect(handCountSentence({ for: 1200, against: 3400 }, ' in 5 states')).toBe('4,600 speakers counted by hand in 5 states: 3,400 against and 1,200 for.')
  })
  it('is the sentence the hero point prints (the caption basis calls the same function)', () => {
    const hero = heroPoints(null, { speakers_for: 2, speakers_against: 7 }, { speakerStates: 3 })
    expect(hero[0]!.line).toBe(handCountSentence({ for: 2, against: 7 }, ' in 3 states'))
  })
})

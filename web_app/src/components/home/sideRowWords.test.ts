import { describe, expect, it } from 'vitest'
import { ALL_QUESTIONS_WORDS, NEUTRAL_COLOUR_WORDS } from '../../utils/allQuestionsWords'
import { sideRowWords } from './shapeMeasure'

describe('the card rows name the colours in the legend’s words (#2944)', () => {
  it('one question chosen (no colour words): against and for', () => {
    expect(sideRowWords(null)).toEqual({ red: 'against', teal: 'for' })
  })
  it('plate readers, All questions: red is opposed, teal backed (owner, #3534), never "for"', () => {
    const w = sideRowWords(ALL_QUESTIONS_WORDS['license-plate-readers'])
    expect(w).toEqual({ red: 'opposed', teal: 'backed' })
    expect(w.teal).not.toBe('for')
  })
  it('data centers, All questions: teal backed, red names the conditions it also counts (#4568)', () => {
    const w = sideRowWords(ALL_QUESTIONS_WORDS['data-centers'])
    expect(w).toEqual({ red: 'opposed or conditions', teal: 'backed' })
    expect(w.red).toContain('conditions')
  })
  it('every topic in the table and the neutral words have short card words', () => {
    for (const w of [...Object.values(ALL_QUESTIONS_WORDS), NEUTRAL_COLOUR_WORDS]) {
      expect(w.tealShort.length).toBeGreaterThan(0)
      expect(w.redShort.length).toBeGreaterThan(0)
      expect(w.tealShort.length + w.redShort.length).toBeLessThanOrEqual(30)
    }
  })
})

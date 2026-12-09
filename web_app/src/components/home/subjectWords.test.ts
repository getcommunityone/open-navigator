import { describe, expect, it } from 'vitest'
import { subjectWords } from './HomeDataStories'

describe('subjectWords (#2916)', () => {
  it('keeps brand names capitalised inside a sentence', () => {
    expect(subjectWords('Flock and license plate readers')).toBe('Flock and license plate readers')
  })
  it('lower-cases ordinary topic names', () => {
    expect(subjectWords('Data Centers')).toBe('data centers')
  })
})

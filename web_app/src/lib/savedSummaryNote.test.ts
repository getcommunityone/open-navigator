import { describe, expect, it } from 'vitest'
import { savedSummaryNote } from './savedSummaryNote'

describe('the note on saved batch numbers (#3903)', () => {
  const now = new Date(2026, 11, 15, 20, 12)

  it('gives the time for numbers counted today', () => {
    expect(savedSummaryNote(new Date(2026, 11, 15, 17, 20).toISOString(), now)).toMatch(
      /^Numbers from 5:20\sPM\. Updating…$/,
    )
  })

  it('adds the day for older numbers', () => {
    expect(savedSummaryNote(new Date(2026, 11, 13, 9, 5).toISOString(), now)).toMatch(
      /^Numbers from December 13, 9:05\sAM\. Updating…$/,
    )
  })

  it('still says the numbers are saved when the time is unreadable', () => {
    expect(savedSummaryNote('', now)).toBe('Saved numbers. Updating…')
  })
})

import { describe, expect, it } from 'vitest'
import { savedSummaryNote } from './savedSummaryNote'

describe('the note on saved batch numbers (#3903)', () => {
  const now = new Date(2026, 11, 15, 20, 12)

  it('gives the time for numbers counted today', () => {
    expect(savedSummaryNote(new Date(2026, 11, 15, 17, 20).toISOString(), false, now)).toMatch(
      /^Numbers from 5:20\sPM\. Updating…$/,
    )
  })

  it('adds the day for older numbers', () => {
    expect(savedSummaryNote(new Date(2026, 11, 13, 9, 5).toISOString(), false, now)).toMatch(
      /^Numbers from December 13, 9:05\sAM\. Updating…$/,
    )
  })

  it('says so when the new count failed', () => {
    expect(savedSummaryNote(new Date(2026, 11, 15, 17, 20).toISOString(), true, now)).toMatch(
      /^Numbers from 5:20\sPM\. Couldn't update them\. Reload the page to try again\.$/,
    )
  })

  it('still says the numbers are saved when the time is unreadable', () => {
    expect(savedSummaryNote('', false, now)).toBe('Saved numbers. Updating…')
  })
})

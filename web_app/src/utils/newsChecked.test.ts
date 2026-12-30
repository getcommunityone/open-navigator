import { describe, expect, it } from 'vitest'
import { newsCheckedLabel } from './newsChecked'

describe('newsCheckedLabel (#5673)', () => {
  const now = new Date('2026-12-30T18:00:00Z')

  it('says the day the news was last checked', () => {
    expect(newsCheckedLabel('2026-12-30T12:00:00Z', now)).toBe('News last checked Dec 30')
  })

  it('names the year when it is not this one', () => {
    expect(newsCheckedLabel('2025-12-31T12:00:00Z', now)).toBe('News last checked Dec 31, 2025')
  })

  it('says nothing when the time is unknown', () => {
    expect(newsCheckedLabel(null, now)).toBeNull()
    expect(newsCheckedLabel(undefined, now)).toBeNull()
    expect(newsCheckedLabel('not a date', now)).toBeNull()
  })
})

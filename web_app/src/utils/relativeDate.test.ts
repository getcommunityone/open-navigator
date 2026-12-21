import { describe, expect, it } from 'vitest'
import { formatRelativeDate } from './relativeDate'

describe('formatRelativeDate', () => {
  const now = new Date('2026-12-20T20:00:00Z')

  it('uses hours/minutes ago for full ISO timestamps within 24 hours', () => {
    expect(formatRelativeDate('2026-12-20T19:59:30Z', now)).toBe('Just now')
    expect(formatRelativeDate('2026-12-20T19:45:00Z', now)).toBe('15 min ago')
    expect(formatRelativeDate('2026-12-20T19:00:00Z', now)).toBe('1 hour ago')
    expect(formatRelativeDate('2026-12-20T15:00:00Z', now)).toBe('5 hours ago')
  })

  it('uses Today / Yesterday / N days ago for recent calendar dates without inventing hours', () => {
    expect(formatRelativeDate('2026-12-20', now)).toBe('Today')
    expect(formatRelativeDate('2026-12-19', now)).toBe('Yesterday')
    expect(formatRelativeDate('2026-12-17', now)).toBe('3 days ago')
    expect(formatRelativeDate('2026-12-08', now)).toBe('12 days ago')
  })

  it('falls back to a short calendar date after 13 days', () => {
    expect(formatRelativeDate('2026-12-01', now)).toBe('Dec 1, 2026')
    expect(formatRelativeDate('2026-11-24', now)).toBe('Nov 24, 2026')
  })
})

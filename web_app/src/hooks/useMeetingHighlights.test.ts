import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import * as highlights from './useMeetingHighlights'

describe('recentMeetingsParams (#5343)', () => {
  it('uses sort=interesting for national scope so home cards are analysed meetings with decisions', () => {
    const fn = (highlights as Record<string, unknown>).recentMeetingsParams as
      | ((scope: highlights.HighlightsScope) => Record<string, unknown>)
      | undefined
    expect(typeof fn).toBe('function')
    expect(fn!({ national: true })).toEqual({
      state: undefined,
      city: undefined,
      jurisdictionId: undefined,
      sort: 'interesting',
      limit: 6,
    })
  })

  it('keeps sort=recent for local state/city and jurisdiction scopes', () => {
    const fn = (highlights as Record<string, unknown>).recentMeetingsParams as
      | ((scope: highlights.HighlightsScope) => Record<string, unknown>)
      | undefined
    expect(typeof fn).toBe('function')
    expect(fn!({ stateCode: 'AL', city: 'Tuscaloosa' })).toEqual({
      state: 'AL',
      city: 'Tuscaloosa',
      jurisdictionId: undefined,
      sort: 'recent',
      limit: 6,
    })
    expect(fn!({ jurisdictionId: 'tuscaloosa_0177256', stateCode: 'AL', city: 'Tuscaloosa' })).toEqual({
      state: undefined,
      city: undefined,
      jurisdictionId: 'tuscaloosa_0177256',
      sort: 'recent',
      limit: 6,
    })
  })

  it('shows a plain analysed-decisions empty message for national scope in MeetingHighlightsTabs', () => {
    const src = readFileSync(
      resolve(__dirname, '../components/place/MeetingHighlights.tsx'),
      'utf8',
    )
    expect(src).toContain('No meetings with analysed decisions are on file yet.')
  })
})

describe('noDisputed (#5824)', () => {
  const block = (id: string, n: number) => ({ id, label: id, placeholder: n === 0, cards: Array.from({ length: n }, () => ({ headline: 'h', jurisdiction: 'j', stats: [] })) })
  it('is empty while only Minutes compared, which ignores the window, has a card', () => {
    expect(highlights.noDisputed({ lenses: [block('contested', 0), block('flags', 1)], activity: [] })).toBe(true)
    expect(highlights.noDisputed({ lenses: [block('flags', 1)], activity: [] })).toBe(true)
  })
  it('is not empty once a disputed decision is there', () => {
    expect(highlights.noDisputed({ lenses: [block('contested', 1), block('flags', 0)], activity: [] })).toBe(false)
  })
})

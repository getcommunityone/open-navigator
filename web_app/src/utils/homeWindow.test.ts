import { describe, expect, it } from 'vitest'
import { cardState, fetchWidening, widenedNote, windowsToTry } from './homeWindow'

describe('windowsToTry (#1877)', () => {
  it('widens month -> quarter -> year -> all', () => {
    expect(windowsToTry('month')).toEqual(['month', 'quarter', 'year', 'all'])
    expect(windowsToTry('year')).toEqual(['year', 'all'])
    expect(windowsToTry('all')).toEqual(['all'])
  })
  it('auto falls through to all time', () => expect(windowsToTry('auto')).toEqual(['auto', 'all']))
})

describe('fetchWidening', () => {
  it('stops at the first window with data', async () => {
    const seen: string[] = []
    const r = await fetchWidening('month', async (w) => { seen.push(w); return w === 'year' ? [1] : [] }, (d) => d.length === 0)
    expect(seen).toEqual(['month', 'quarter', 'year'])
    expect(r).toMatchObject({ window: 'year', requested: 'month', widened: true })
  })
  it('does not widen when the first window has data', async () => {
    const r = await fetchWidening('month', async () => [1], (d) => d.length === 0)
    expect(r.widened).toBe(false)
  })
  it('returns the honest empty result when no window has anything', async () => {
    const r = await fetchWidening('month', async () => [] as number[], (d) => d.length === 0)
    expect(r.window).toBe('all')
    expect(r.data).toEqual([])
  })
  it('throws a first-request failure, but keeps the empty result if a wider step fails', async () => {
    await expect(fetchWidening('month', async () => { throw new Error('x') }, () => true)).rejects.toThrow('x')
    const r = await fetchWidening('month', async (w) => { if (w !== 'month') throw new Error('x'); return [] as number[] }, (d) => d.length === 0)
    expect(r.window).toBe('month')
  })
})

describe('widenedNote', () => {
  it('names both windows', () => expect(widenedNote('month', 'year', true)).toBe('Nothing in the past month — showing the past year.'))
  it('is null when nothing widened', () => expect(widenedNote('month', 'month', false)).toBeNull())
  it('says "recent" for auto', () => expect(widenedNote('auto', 'all', true)).toBe('Nothing recent — showing all time.'))
})

describe('cardState: retry-then-error', () => {
  it('stays loading while pending or retrying', () => expect(cardState({ isPending: true, isError: false, hasData: false, empty: true })).toBe('loading'))
  it('is error only once the retry failed with nothing to show', () => {
    expect(cardState({ isPending: false, isError: true, hasData: false, empty: true })).toBe('error')
    expect(cardState({ isPending: false, isError: true, hasData: true, empty: false })).toBe('ready')
  })
  it('separates empty from ready', () => {
    expect(cardState({ isPending: false, isError: false, hasData: true, empty: true })).toBe('empty')
    expect(cardState({ isPending: false, isError: false, hasData: true, empty: false })).toBe('ready')
  })
})

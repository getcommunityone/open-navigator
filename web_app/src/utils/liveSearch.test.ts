import { describe, expect, it } from 'vitest'
import { liveQuery } from './liveSearch'

describe('liveQuery (#5277)', () => {
  it('runs new words, clears on an empty box, and waits after one letter', () => {
    expect(liveQuery('oral health ', '')).toBe('oral health')
    expect(liveQuery('', 'oral health')).toBeNull()
    expect(liveQuery('o', '')).toBeUndefined()
    expect(liveQuery('oral health ', 'oral health')).toBeUndefined()
  })
})

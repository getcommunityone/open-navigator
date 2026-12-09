import { describe, expect, it } from 'vitest'
import { keepSameMap } from './keepSameMap'

// #2721: a story's county map keeps its last reading while a new question or compare loads, but never another map's.
describe('keepSameMap', () => {
  const prev = { by_place: [1] }
  it('keeps the previous reading for the same topic and state (a question or compare change)', () => {
    expect(keepSameMap(42, 'AL')(prev, { queryKey: ['topic-story', 42, 'places', 'AL', 'support', 'speed'] })).toBe(prev)
  })
  it('drops it when the topic or the state changes (a different map)', () => {
    expect(keepSameMap(42, 'AL')(prev, { queryKey: ['topic-story', 7, 'places', 'AL', 'support', ''] })).toBeUndefined()
    expect(keepSameMap(42, 'AL')(prev, { queryKey: ['topic-story', 42, 'places', 'GA', 'support', ''] })).toBeUndefined()
    expect(keepSameMap(42, 'AL')(undefined, undefined)).toBeUndefined()
  })
})

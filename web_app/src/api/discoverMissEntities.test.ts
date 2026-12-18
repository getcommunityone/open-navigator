import { describe, expect, it } from 'vitest'
import { DISCOVER_MISS_ENTITIES, normalizeDiscoverMissEntity } from './batchJobs'

describe('discover-misses entity filter (#3947, #4557)', () => {
  it('offers the five government types Discover counts, special districts last', () => {
    expect([...DISCOVER_MISS_ENTITIES]).toEqual([
      'counties',
      'cities',
      'townships',
      'school_districts',
      'special_districts',
    ])
  })

  it('reads municipalities as cities and drops unknown values', () => {
    expect(normalizeDiscoverMissEntity('municipalities')).toBe('cities')
    expect(normalizeDiscoverMissEntity('School_Districts')).toBe('school_districts')
    expect(normalizeDiscoverMissEntity('special_districts')).toBe('special_districts')
    expect(normalizeDiscoverMissEntity('parishes')).toBe('')
    expect(normalizeDiscoverMissEntity(null)).toBe('')
  })
})

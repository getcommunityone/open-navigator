import { describe, expect, it } from 'vitest'
import { DISCOVER_MISS_ENTITIES, normalizeDiscoverMissEntity } from './batchJobs'

describe('discover-misses entity filter (#3947)', () => {
  it('offers the four government types Discover counts', () => {
    expect([...DISCOVER_MISS_ENTITIES]).toEqual(['counties', 'cities', 'townships', 'school_districts'])
  })

  it('reads municipalities as cities and drops unknown values', () => {
    expect(normalizeDiscoverMissEntity('municipalities')).toBe('cities')
    expect(normalizeDiscoverMissEntity('School_Districts')).toBe('school_districts')
    expect(normalizeDiscoverMissEntity('parishes')).toBe('')
    expect(normalizeDiscoverMissEntity(null)).toBe('')
  })
})

import { describe, expect, it } from 'vitest'
import { topicSites } from './mapLayer'


describe('topicSites (#2424)', () => {
  it('passes the sites on for the data-centers topic', () => {
    expect(topicSites('data-centers', [1, 2])).toEqual([1, 2])
    expect(topicSites('data-centers', undefined)).toBeNull()
  })
  it('drops cached data-center sites on any other topic', () => {
    expect(topicSites('jobs-and-workforce', [1, 2])).toBeNull()
    expect(topicSites(null, [1])).toBeNull()
  })
})

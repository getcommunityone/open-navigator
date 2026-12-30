import { describe, expect, it } from 'vitest'
import { MEETING_TOPICS } from '../../utils/meetingTopics'
import { PLACES_MAPS, placesMapFor, placesMapOf, placesTitle } from './placesMaps'

const of = (search: string) => placesMapOf(new URLSearchParams(search))?.layer ?? null

describe('the maps of places (#5631)', () => {
  it('has one for every topic we hold places for, and none for short-term rentals', () => {
    for (const t of MEETING_TOPICS) expect(placesMapFor(t.slug) != null, t.slug).toBe(t.slug !== 'short-term-rentals')
    const topics = MEETING_TOPICS.map((t) => t.slug)
    for (const m of PLACES_MAPS) expect(topics).toContain(m.topic)
  })

  it('reads the map from the address, the old camera address included', () => {
    expect(of('places=sites&map_state=VA')).toBe('sites')
    expect(of('cameras=1&map_state=AL')).toBe('cameras')
    expect(of('places=shelters&cameras=1')).toBe('shelters')
    expect(of('places=unknown')).toBeNull()
    expect(of('cameras=0')).toBeNull()
    expect(of('')).toBeNull()
  })

  it('titles a map with its count and never says which place has the most', () => {
    const sites = placesMapFor('data-centers')!
    expect(placesTitle(sites, 2136, 'the United States')).toBe('2,136 data center sites mapped in the United States')
    expect(placesTitle(sites, 1, 'Vermont')).toBe('1 data center site mapped in Vermont')
    expect(placesTitle(sites, 0, 'Vermont')).toBe('No data center sites are mapped in Vermont')
    for (const m of PLACES_MAPS) expect(placesTitle(m, 12, 'Ohio')).not.toMatch(/most|highest/)
  })
})

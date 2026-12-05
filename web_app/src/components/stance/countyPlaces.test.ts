import { describe, expect, it } from 'vitest'
import { COUNTY_MEETINGS_SHOWN, MAX_COUNTY_PLACE_IDS, countyPlaceIds, meetingDateLabel, placeKind, placesInCounty, ringLabel, townName, visibleMeetings } from './countyPlaces'
import { boxesOverlap, pickLabelSlots, type LabelBox } from './labelCollision'

const p = (id: string, name: string, type: string, meetings: number) => ({ jurisdiction_id: id, jurisdiction_name: name, jurisdiction_type: type, meetings })

describe('placesInCounty (#1707)', () => {
  it('lists towns and school districts by meetings, and keeps the county government apart', () => {
    const r = placesInCounty([p('a', 'Dale city', 'municipality', 2), p('b', 'Dale County Schools', 'school_district', 5), p('c', 'Dale County', 'county', 9)])
    expect(r.towns.map((x) => x.jurisdiction_id)).toEqual(['b', 'a'])
    expect(r.governments.map((x) => x.jurisdiction_id)).toEqual(['c'])
  })
  it('says nothing for a county with no record', () => {
    expect(placesInCounty(undefined)).toEqual({ towns: [], governments: [] })
    expect(placesInCounty([p('a', 'Dale', 'municipality', 0)])).toEqual({ towns: [], governments: [] })
  })
  it('names a school district as one, in the aria label', () => {
    expect(placeKind(p('b', 'X Schools', 'school_district', 1))).toBe('school district')
    expect(ringLabel(p('b', 'X Schools', 'school_district', 1))).toBe('X Schools, school district: 1 meeting')
    expect(townName(p('a', 'Casa Grande city', 'municipality', 1))).toBe('Casa Grande')
  })
})

describe('pickLabelSlots (#1707)', () => {
  const box = (x: number): LabelBox => [x, 0, x + 10, 5]
  it('hides the lower-priority label that collides, keeps the first', () => {
    const slots = pickLabelSlots([{ key: 'big', tries: [box(0)] }, { key: 'small', tries: [box(5)] }, { key: 'far', tries: [box(50)] }], { x0: 0, x1: 100 })
    expect([...slots.keys()]).toEqual(['big', 'far'])
  })
  it('falls to the next position when the first collides or leaves the map', () => {
    const slots = pickLabelSlots([{ key: 'a', tries: [box(0)] }, { key: 'b', tries: [box(2), box(20)] }, { key: 'c', tries: [box(-5), box(90)] }], { x0: 0, x1: 100 })
    expect(slots.get('b')).toBe(1)
    expect(slots.get('c')).toBe(1)
  })
  it('treats touching boxes as free', () => {
    expect(boxesOverlap([0, 0, 10, 5], [10, 0, 20, 5])).toBe(false)
  })
})

describe('county meetings helpers (#1894)', () => {
  it('lists the towns then the county government that have meetings, and skips empty places', () => {
    const ids = countyPlaceIds([p('a', 'Alpha city', 'city', 2), p('c', 'Beta County', 'county', 1), p('z', 'Zed town', 'town', 0), p('b', 'Beta town', 'town', 5)])
    expect(ids).toEqual(['b', 'a', 'c'])
    expect(countyPlaceIds(undefined)).toEqual([])
  })
  it('never sends more ids than the endpoint reads', () => {
    const many = Array.from({ length: 80 }, (_, i) => p(`j${i}`, `Town ${i}`, 'town', 1))
    expect(countyPlaceIds(many)).toHaveLength(MAX_COUNTY_PLACE_IDS)
  })
  it('shows the first three, then all on More, and counts the hidden', () => {
    const five = [1, 2, 3, 4, 5]
    expect(visibleMeetings(five, false)).toEqual({ shown: [1, 2, 3], hidden: 2 })
    expect(visibleMeetings(five, true)).toEqual({ shown: five, hidden: 0 })
    expect(visibleMeetings([1], false)).toEqual({ shown: [1], hidden: 0 })
    expect(COUNTY_MEETINGS_SHOWN).toBe(3)
  })
  it('reads the ISO date without a timezone shift, and says nothing for none', () => {
    expect(meetingDateLabel('2026-05-07')).toBe('May 7, 2026')
    expect(meetingDateLabel('2026-01-01T00:00:00')).toBe('January 1, 2026')
    expect(meetingDateLabel(null)).toBe('')
    expect(meetingDateLabel('soon')).toBe('')
  })
})

import { describe, expect, it } from 'vitest'
import { approximateLine, pinSpots } from './decisionPins'

const pin = (id: string, latitude: number, longitude: number) => ({ event_decision_id: id, latitude, longitude })

describe('pinSpots', () => {
  it('keeps every decision that shares a point, in order', () => {
    const spots = pinSpots([pin('a', 30.5, -88.5), pin('b', 31, -88), pin('c', 30.5, -88.5)])
    expect(spots.map((s) => s.pins.map((p) => p.event_decision_id))).toEqual([['a', 'c'], ['b']])
  })

  it('lists a decision about two homes in one tract once', () => {
    const spots = pinSpots([pin('a', 30.5, -88.5), pin('b', 30.5, -88.5), pin('a', 30.5, -88.5), pin('a', 31, -88)])
    expect(spots.map((s) => s.pins.map((p) => p.event_decision_id))).toEqual([['a', 'b'], ['a']])
  })

  it('has nothing to draw without pins', () => expect(pinSpots([])).toEqual([]))
})

it('says a home’s place is approximate, and says nothing about an exact one', () => {
  const at = pin('a', 30.5, -88.5)
  expect(approximateLine({ ...at, location_is_approximate: true, area_name: 'northeast Springfield near Main St and I-20 (ZIP 35404)' })).toBe(
    'Approximate location: a point inside northeast Springfield near Main St and I-20 (ZIP 35404)',
  )
  expect(approximateLine({ ...at, location_is_approximate: true, area_name: null })).toBe('Approximate location: a point inside its Census area')
  expect(approximateLine({ ...at, location_is_approximate: false })).toBeNull()
  expect(approximateLine(at)).toBeNull()
})

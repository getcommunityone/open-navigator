import { describe, expect, it } from 'vitest'
import { approximateLine, pinSpots } from './decisionPins'

const pin = (id: string, latitude: number, longitude: number) => ({ id, latitude, longitude })

describe('pinSpots', () => {
  it('keeps every decision that shares a point, in order', () => {
    const spots = pinSpots([pin('a', 30.5, -88.5), pin('b', 31, -88), pin('c', 30.5, -88.5)])
    expect(spots.map((s) => s.pins.map((p) => p.id))).toEqual([['a', 'c'], ['b']])
  })

  it('has nothing to draw without pins', () => expect(pinSpots([])).toEqual([]))
})

it('says a home’s place is approximate, and says nothing about an exact one', () => {
  const at = pin('a', 30.5, -88.5)
  expect(approximateLine({ ...at, location_is_approximate: true, area_name: 'Census block group 2, tract 125.02' })).toBe(
    'Approximate location: the middle of Census block group 2, tract 125.02',
  )
  expect(approximateLine({ ...at, location_is_approximate: true, area_name: null })).toBe('Approximate location: the middle of the neighborhood')
  expect(approximateLine({ ...at, location_is_approximate: false })).toBeNull()
  expect(approximateLine(at)).toBeNull()
})

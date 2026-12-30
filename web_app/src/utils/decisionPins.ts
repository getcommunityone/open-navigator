// #5560: the decisions map draws one dot per point. A private home is placed at the middle of its Census block group, so several homes
// share a point; drawn as one dot each, only the top one could be opened.

export interface PlacedPin {
  latitude: number
  longitude: number
  location_is_approximate?: boolean
  area_name?: string | null
}

export interface PinSpot<T> {
  key: string
  latitude: number
  longitude: number
  pins: T[]
}

/** The pins grouped by the point they stand on, in the order they came. */
export function pinSpots<T extends PlacedPin>(pins: readonly T[]): PinSpot<T>[] {
  const spots = new Map<string, PinSpot<T>>()
  for (const pin of pins) {
    const key = `${pin.latitude.toFixed(5)},${pin.longitude.toFixed(5)}`
    const spot = spots.get(key)
    if (spot) spot.pins.push(pin)
    else spots.set(key, { key, latitude: pin.latitude, longitude: pin.longitude, pins: [pin] })
  }
  return [...spots.values()]
}

/** "Approximate location: the middle of Census block group 2, tract 125.02", or null for an exact place. */
export function approximateLine(pin: PlacedPin): string | null {
  return pin.location_is_approximate ? `Approximate location: the middle of ${pin.area_name || 'the neighborhood'}` : null
}

// #5560: the decisions map draws one dot per point. A private home is placed at one point inside its Census area, so the homes there
// share a point; drawn as one dot each, only the top one could be opened.

export interface PlacedPin {
  event_decision_id: number | string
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

/** The pins grouped by the point they stand on, in the order they came. A decision about two homes in one tract is listed once there. */
export function pinSpots<T extends PlacedPin>(pins: readonly T[]): PinSpot<T>[] {
  const spots = new Map<string, PinSpot<T>>()
  for (const pin of pins) {
    const key = `${pin.latitude.toFixed(5)},${pin.longitude.toFixed(5)}`
    const spot = spots.get(key)
    if (spot) {
      if (!spot.pins.some((p) => p.event_decision_id === pin.event_decision_id)) spot.pins.push(pin)
    } else spots.set(key, { key, latitude: pin.latitude, longitude: pin.longitude, pins: [pin] })
  }
  return [...spots.values()]
}

/** "Approximate location: a point inside northeast Springfield near Main St", or null for an exact place. */
export function approximateLine(pin: PlacedPin): string | null {
  return pin.location_is_approximate ? `Approximate location: a point inside ${pin.area_name || 'its Census area'}` : null
}

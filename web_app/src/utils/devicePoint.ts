// The device's location, asked for once, when the reader presses the button (#4312, #4340). It stands in for a street
// address, which we never ask for. Callers send it in a request body and keep it nowhere.

export interface DevicePoint {
  latitude: number
  longitude: number
}

/** Past this many meters the device only knows the general area, which can be across the city limits. */
export const ROUGH_METERS = 250

/** The point to send, rounded to about 11 meters, or null when the device only knows roughly where it is. */
export function pointToSend(c: { latitude: number; longitude: number; accuracy: number }): DevicePoint | null {
  if (!(c.accuracy <= ROUGH_METERS)) return null
  const round = (n: number) => Math.round(n * 10000) / 10000
  return { latitude: round(c.latitude), longitude: round(c.longitude) }
}

/** The reader's point, or why there is none: the device only knows roughly, or it wouldn't say. */
export function askDevicePoint(): Promise<DevicePoint | 'rough' | 'failed'> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve('failed')
    navigator.geolocation.getCurrentPosition(
      (position) => resolve(pointToSend(position.coords) ?? 'rough'),
      () => resolve('failed'),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    )
  })
}

export const LOCATION_ROUGH = 'Your device only knows roughly where you are, so we can’t be sure. Use your ZIP code instead.'
export const LOCATION_FAILED = 'We couldn’t get your location. Use your ZIP code instead.'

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

/** Why there is no point: the device only knows roughly, the reader said no, it took too long, or it couldn't tell. */
export type NoPoint = 'rough' | 'refused' | 'late' | 'failed'

/** The reader's point, or why there is none. */
export function askDevicePoint(): Promise<DevicePoint | NoPoint> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve('failed')
    navigator.geolocation.getCurrentPosition(
      (position) => resolve(pointToSend(position.coords) ?? 'rough'),
      // The browser's own codes: 1 is a refusal, 3 a timeout.
      (error) => resolve(error?.code === 1 ? 'refused' : error?.code === 3 ? 'late' : 'failed'),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    )
  })
}

export const LOCATION_ROUGH = 'Your device only knows roughly where you are, so we can’t be sure. Use your ZIP code instead.'
export const LOCATION_FAILED = 'We couldn’t get your location. Use your ZIP code instead.'
export const LOCATION_REFUSED = 'Your browser didn’t share your location. Use your ZIP code instead.'
export const LOCATION_LATE = 'Your device took too long to say where you are. Try again, or use your ZIP code.'

/** Why there is no point, in one line. */
export function noPointLine(why: NoPoint): string {
  return { rough: LOCATION_ROUGH, refused: LOCATION_REFUSED, late: LOCATION_LATE, failed: LOCATION_FAILED }[why]
}

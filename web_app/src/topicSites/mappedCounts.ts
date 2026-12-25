// The one count of the thing itself a topic's state page leads with (#5254): the number the topic's map draws from.
import { fetchAlprCameraStates } from '../api/alprCameras'
import { fetchCrashStates } from '../api/deadlyCrashes'
import { fetchEntertainmentLocationStates } from '../api/entertainmentLocations'
import { fetchShelterPoints } from '../api/shelters'

export interface MappedCount {
  count: number
  /** "cameras on the map": the state's name follows. */
  label: string
  detail: string | null
}

const COUNTS: Record<string, (state: string) => Promise<MappedCount | null>> = {
  'license-plate-readers': async (state) => {
    const d = await fetchAlprCameraStates()
    if (!d.available) return null
    return { count: d.states.find((s) => s.state_code === state)?.cameras ?? 0, label: 'cameras on the map', detail: 'Put there by volunteers, so there may be more.' }
  },
  'traffic-safety': async (state) => {
    const d = await fetchCrashStates()
    if (!d.available) return null
    return { count: d.states.find((s) => s.state_code === state)?.crashes ?? 0, label: 'deadly crashes mapped', detail: d.first_year && d.last_year ? `${d.first_year} to ${d.last_year}. From the federal record.` : 'From the federal record.' }
  },
  'homelessness-and-shelters': async (state) => {
    const d = await fetchShelterPoints({ state })
    if (!d.available) return null
    return { count: d.total ?? 0, label: 'shelters on the map', detail: 'Shelters that keep their location private are left out.' }
  },
  entertainment: async (state) => {
    const d = await fetchEntertainmentLocationStates()
    if (!d.available) return null
    return { count: d.states.find((s) => s.state_code === state)?.total ?? 0, label: 'venues and parks on the map', detail: 'From OpenStreetMap, where volunteers add them, so there may be more.' }
  },
}

export const hasMappedCount = (slug: string): boolean => slug in COUNTS

/** The state's count, or null when the source isn't published. Never a stand-in. */
export function fetchMappedCount(slug: string, state: string): Promise<MappedCount | null> {
  return COUNTS[slug]?.(state) ?? Promise.resolve(null)
}

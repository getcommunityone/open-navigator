// The one real count of "the thing itself" each topic tile on /stories shows (#5250): sites, cameras, shelters. Each reads
// the same source, with the same rule, as the home card or that topic's map, so the numbers match (AGENTS.md, #5103).
// A topic that isn't here has no count of its own: its tile shows its description, never a stand-in number.
import { fetchAlprCameraStates } from '../api/alprCameras'
import { fetchDataCenterSites } from '../api/dataCenters'
import { fetchCrashStates } from '../api/deadlyCrashes'
import { fetchEntertainmentLocationStates } from '../api/entertainmentLocations'
import { fetchHealthCenterStates } from '../api/healthCenters'
import { fetchJobResourcePoints } from '../api/jobResources'
import { fetchStationStates, type StationKind } from '../api/publicSafetyStations'
import { fetchShelterStates } from '../api/shelters'
import { activeSiteCount } from './homeSignals'

export interface TopicThing {
  one: string
  many: string
  /** Shared with the page that already shows this count, so both read one answer. */
  queryKey: (stateCode?: string) => readonly unknown[]
  /** The answer as it is cached. */
  load: (stateCode?: string) => Promise<unknown>
  /** The count for the state, or the country; null when the source isn't published here. */
  count: (data: never, stateCode?: string) => number | null
  /** The years a count covers, when it is a count over time. */
  years?: (data: never) => string | null
  /** Who the number comes from, printed under it. */
  source: string
  /** Where the number comes from and what it leaves out, for the "i". */
  how: string
}

type ByState = { available: boolean; states: { state_code: string }[] }

/** A total kept per state: the state's own row (0 when it has none), or the country's. */
function perState<T extends ByState>(row: (r: T['states'][number]) => number, national?: (d: T) => number) {
  return (d: T, state?: string): number | null => {
    if (!d.available) return null
    if (!state) return national ? national(d) : d.states.reduce((n, r) => n + row(r), 0)
    const r = d.states.find((x) => x.state_code === state)
    return r ? row(r) : 0
  }
}

/** Keeps each entry's own answer type while the table stays one plain record. */
function thing<T>(t: Omit<TopicThing, 'load' | 'count' | 'years'> & { load: (s?: string) => Promise<T>; count: (d: T, s?: string) => number | null; years?: (d: T) => string | null }): TopicThing {
  return t as unknown as TopicThing
}

const stations = (kind: StationKind, one: string, many: string) =>
  thing({
    one,
    many,
    queryKey: () => ['public-safety', 'station-states', kind],
    load: () => fetchStationStates(kind),
    count: perState((r) => r.stations, (d) => d.total),
    source: 'USGS National Structures Dataset',
    how: 'Counted from the USGS National Structures Dataset. A station it does not list is not counted.',
  })

const venues = { queryKey: () => ['entertainment-locations', 'states'], load: fetchEntertainmentLocationStates }

export const TOPIC_THINGS: Record<string, TopicThing> = {
  'data-centers': thing({
    one: 'data center site',
    many: 'data center sites',
    queryKey: (s) => ['data-center-sites-count', s ?? ''],
    load: (s) => fetchDataCenterSites({ state: s, limit: 1 }),
    // No sites at all means the list isn't published here, never a real zero.
    count: (d) => activeSiteCount(d) || null,
    source: 'US Data Center Registry and Epoch AI',
    how: 'Sites planned, being built or running, from the US Data Center Registry and Epoch AI. Cancelled sites, and sites their source has dropped, are left out.',
  }),
  'license-plate-readers': thing({
    one: 'license plate camera',
    many: 'license plate cameras',
    queryKey: () => ['alpr-camera-states'],
    load: fetchAlprCameraStates,
    count: perState((r) => r.cameras, (d) => d.total),
    source: 'DeFlock, a volunteer map',
    how: 'Cameras that volunteers have mapped on OpenStreetMap through DeFlock. Cameras nobody has mapped are not counted.',
  }),
  'homelessness-and-shelters': thing({
    one: 'shelter',
    many: 'shelters',
    queryKey: () => ['homeless-resources', 'shelter-states'],
    load: fetchShelterStates,
    count: perState((r) => r.shelters, (d) => d.total),
    source: 'Public shelter lists',
    how: 'Shelters on public lists that have an address we could map. A shelter that isn’t on those lists, or whose address we couldn’t map, is not counted.',
  }),
  'traffic-safety': thing({
    one: 'deadly crash',
    many: 'deadly crashes',
    queryKey: () => ['deadly-crashes', 'states'],
    load: fetchCrashStates,
    count: perState((r) => r.crashes, (d) => d.crashes),
    years: (d) => (d.first_year && d.last_year ? (d.first_year === d.last_year ? d.first_year : `${d.first_year} to ${d.last_year}`) : null),
    source: 'Federal crash records (NHTSA)',
    how: 'Crashes in which someone died, from the federal crash records (NHTSA FARS), for the years shown.',
  }),
  entertainment: thing({
    ...venues,
    one: 'park or venue',
    many: 'parks and venues',
    count: perState((r) => r.total),
    source: 'OpenStreetMap, a volunteer map',
    how: 'Parks, music venues, arenas and stadiums mapped on OpenStreetMap. A place nobody has mapped is not counted.',
  }),
  'parks-funding': thing({
    ...venues,
    one: 'park',
    many: 'parks',
    count: perState((r) => r.parks),
    source: 'OpenStreetMap, a volunteer map',
    how: 'Parks mapped on OpenStreetMap. A park nobody has mapped is not counted.',
  }),
  'access-to-health-care': thing({
    one: 'health center',
    many: 'health centers',
    queryKey: () => ['health-centers', 'states'],
    load: fetchHealthCenterStates,
    count: perState((r) => r.centers, (d) => d.total),
    source: 'Federal list (HRSA)',
    how: 'Health centers from the federal list (HRSA). Hospitals and private offices are not counted.',
  }),
  'jobs-and-workforce': thing({
    one: 'job center',
    many: 'job centers',
    queryKey: () => ['job-resources', 'points', 'count'],
    load: () => fetchJobResourcePoints(),
    count: (d, s) => (d.available ? d.points.filter((p) => !s || p.state_code === s).length : null),
    source: 'U.S. Department of Labor',
    how: 'American Job Centers with a mapped address, from the U.S. Department of Labor.',
  }),
  'fire-and-ems': stations('fire_ems', 'fire or EMS station', 'fire and EMS stations'),
  'police-staffing': stations('police', 'police station', 'police stations'),
}

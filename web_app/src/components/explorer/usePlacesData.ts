import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchJobResourcePoints } from '../../api/jobResources'
import { fetchShelterPoints } from '../../api/shelters'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { SHELTER_PRIVACY_NOTE } from '../stance/mapLayer'
import { usePointStates, type PointLayer, type PointState } from '../stance/pointLayers'
import { dataCenterSitePointsQuery } from '../stance/sitePointsQuery'
import { SITE_STYLE, drawableSites, stateBubbleTitle, stateSiteBubbles, toJobSite, toShelterSite, type MapSite } from '../stance/siteMarkers'
import type { PlacesLayer, PlacesMap } from './placesMaps'

type DrawnSite = ReturnType<typeof drawableSites>[number]

/** Layers short enough to send one by one; the server groups the rest (`pointLayers.ts`). */
const SITE_LAYERS: readonly PlacesLayer[] = ['sites', 'shelters', 'jobs']
export const isSiteLayer = (l: PlacesLayer): l is 'sites' | 'shelters' | 'jobs' => SITE_LAYERS.includes(l)
export const pointLayerFor = (l: PlacesLayer): PointLayer | null => (isSiteLayer(l) ? null : (l as PointLayer))

const BASIS: Record<'sites' | 'shelters' | 'jobs', string> = {
  sites: 'Data center sites on public lists that are operating, being built or planned, and have a location. A site with no location isn’t counted here, and there may be sites nobody has listed.',
  shelters: `Shelters on public lists that have a location. ${SHELTER_PRIVACY_NOTE}`,
  jobs: 'American Job Centers in the U.S. Department of Labor’s list that have a location.',
}

/** Each state's count of the sites drawn, in the shape the grouped layers use, so both kinds of map draw the same circles. */
export function siteStates(sites: readonly DrawnSite[]): PointState[] {
  return stateSiteBubbles(sites, () => [0, 0], 1).map((b) => ({ code: b.code, n: b.n, title: stateBubbleTitle(STATE_CODE_TO_NAME[b.code] ?? b.code, b) }))
}

/** "1,086 operating, 254 under construction, 796 planned": what the data center pins are. Null for one kind of place. */
export function siteMix(sites: readonly DrawnSite[]): string | null {
  const parts = (['operating', 'under_construction', 'planned'] as const).flatMap((s) => {
    const n = sites.filter((x) => x.status === s).length
    return n > 0 ? [`${n.toLocaleString('en-US')} ${SITE_STYLE[s].words}`] : []
  })
  return parts.length ? `${parts.join(', ')}.` : null
}

export interface PlacesData {
  isPending: boolean
  isError: boolean
  available: boolean
  retry: () => void
  states: PointState[]
  /** Every site, for a layer sent one by one; empty for a layer the server groups. */
  sites: DrawnSite[]
  /** How many places the map counts in a state, or in the country. */
  total: (code: string | null) => number
  /** A second sentence about them, and what the numbers leave out. */
  detail: (code: string | null) => string | null
  basis: (code: string | null) => string | null
}

const stale = 30 * 60_000

/** A places map's numbers. The title, the circles, the list and a state's pins all read this one answer (#5103). */
export function usePlacesData(m: PlacesMap): PlacesData {
  const points = usePointStates(pointLayerFor(m.layer))
  // The same cached answers the Home and story maps use.
  const dataCenters = useQuery({ ...dataCenterSitePointsQuery(), enabled: m.layer === 'sites' })
  const shelters = useQuery({
    queryKey: ['homeless-resources', 'shelter-points', 'all'],
    queryFn: () => fetchShelterPoints().then((d) => ({ items: (d.items ?? []).map(toShelterSite) as MapSite[] })),
    staleTime: stale,
    retry: 1,
    enabled: m.layer === 'shelters',
  })
  const jobs = useQuery({
    queryKey: ['job-resources', 'points', 'all'],
    queryFn: () => fetchJobResourcePoints().then((d) => ({ items: (d.points ?? []).map(toJobSite) as MapSite[] })),
    staleTime: stale,
    retry: 1,
    enabled: m.layer === 'jobs',
  })
  const siteQuery = m.layer === 'shelters' ? shelters : m.layer === 'jobs' ? jobs : dataCenters
  const items = isSiteLayer(m.layer) ? siteQuery.data?.items : undefined
  const sites = useMemo(() => (items ? drawableSites(items) : []), [items])
  const states = useMemo(() => (isSiteLayer(m.layer) ? siteStates(sites) : points.data?.states ?? []), [m.layer, sites, points.data])
  const q = isSiteLayer(m.layer) ? siteQuery : points
  const inScope = (code: string | null) => (code ? sites.filter((s) => s.stateCode === code) : sites)
  return {
    isPending: q.isPending,
    isError: q.isError,
    available: isSiteLayer(m.layer) ? sites.length > 0 : Boolean(points.data?.available),
    retry: () => void q.refetch(),
    states,
    sites,
    total: (code) => (isSiteLayer(m.layer) ? inScope(code).length : states.filter((s) => !code || s.code === code).reduce((a, s) => a + s.n, 0)),
    detail: (code) => (m.layer === 'sites' ? siteMix(inScope(code)) : m.layer === 'cameras' || isSiteLayer(m.layer) ? null : points.data?.line(code)?.text ?? null),
    basis: (code) => (isSiteLayer(m.layer) ? BASIS[m.layer] : points.data?.line(code)?.basis ?? null),
  }
}

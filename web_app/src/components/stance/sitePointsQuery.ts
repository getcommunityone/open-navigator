import type { QueryClient } from '@tanstack/react-query'
import { fetchDataCenterSitePoints } from '../../api/dataCenters'
import { toMapSite, type MapSite } from './siteMarkers'

/**
 * #2784: the one cache entry for every data center site, shared by the national squares map (`StoryStatesMap`) and the
 * drilled shape map (`HomeShapeMap`). Both must read and write the same shape, `{ items: MapSite[] }`: before #2784 the
 * squares cached mapped sites and the shape map cached the raw API rows under the same key, so the map that loaded second
 * mapped them again (or not at all) and drew no sites after a drill, or no state circles after "National".
 * Never declare this key anywhere else; `sitePointsQuery.test.ts` fails if a module does.
 */
export const DATA_CENTER_SITE_POINTS_KEY = ['data-centers', 'site-points', 'all'] as const

export interface SitePointsData {
  items: MapSite[]
}

export function dataCenterSitePointsQuery() {
  return {
    queryKey: [...DATA_CENTER_SITE_POINTS_KEY] as string[],
    queryFn: async (): Promise<SitePointsData> => {
      const d = await fetchDataCenterSitePoints()
      return { items: (d.items ?? []).map(toMapSite) }
    },
    staleTime: 30 * 60_000,
    retry: 1,
  }
}

/**
 * #3408: a drilled state's sites alone (`?state=`), so a drill straight into a state no longer downloads every site in
 * the country (about 1.2 MB raw). When the national entry is already cached (a drill from the squares map), the state's
 * sites are taken from it and nothing is fetched, which keeps #2784's "a drill from the squares finds its sites".
 * The national map still reads `DATA_CENTER_SITE_POINTS_KEY` only; a state entry never stands in for the whole country.
 */
export function stateSitePointsQuery(qc: QueryClient, state: string) {
  const code = state.toUpperCase()
  const fromNational = (): SitePointsData | undefined => {
    const all = qc.getQueryData<SitePointsData>([...DATA_CENTER_SITE_POINTS_KEY] as string[])
    return all ? { items: all.items.filter((s) => s.stateCode === code) } : undefined
  }
  return {
    queryKey: ['data-centers', 'site-points', 'state', code] as string[],
    queryFn: async (): Promise<SitePointsData> => {
      const seeded = fromNational()
      if (seeded) return seeded
      const d = await fetchDataCenterSitePoints({ state: code })
      return { items: (d.items ?? []).map(toMapSite) }
    },
    initialData: fromNational,
    initialDataUpdatedAt: () => qc.getQueryState([...DATA_CENTER_SITE_POINTS_KEY] as string[])?.dataUpdatedAt,
    staleTime: 30 * 60_000,
    retry: 1,
  }
}

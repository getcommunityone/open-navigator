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

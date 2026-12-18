import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, fetchTopo } from '../../lib/dotMatrix'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { MAP_COUNTY_PARAM, mapCounty, withMapCounty } from '../../utils/mapDrill'
import { useMapCounty } from '../../hooks/useMapDrill'

const countyLabel = (n: string) => (/county|parish|borough|city/i.test(n) ? n : `${n} County`)

interface CountyShapes {
  objects?: { counties?: { geometries?: { id?: string | number; properties?: { name?: string } | null }[] } }
}

/** The county's name from the map's own shapes; null when the shapes have no such county. */
export function countyNameIn(topo: unknown, geoid: string): string | null {
  const g = (topo as CountyShapes | undefined)?.objects?.counties?.geometries?.find((x) => String(x.id).padStart(5, '0') === geoid)
  return g?.properties?.name ? countyLabel(g.properties.name) : null
}

/**
 * #4254: the county the address opens on a state's map, named, with the way back to the whole state. An address naming a
 * county this state doesn't have shows the state, and the code is dropped from the address.
 */
export default function MapCountyOpen({ stateCode }: { stateCode: string }) {
  const [sp, setSp] = useSearchParams()
  const { county, open } = useMapCounty(stateCode)
  const asked = sp.get(MAP_COUNTY_PARAM)
  const topo = useQuery({
    queryKey: ['us-atlas-counties-albers'],
    queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO),
    staleTime: 1000 * 60 * 60,
    enabled: Boolean(county),
  })
  const name = county && topo.data ? countyNameIn(topo.data, county) : null
  const unknown = asked != null && (!mapCounty(sp, stateCode) || (topo.data != null && !name))
  useEffect(() => {
    if (unknown) setSp((prev) => withMapCounty(prev, null), { replace: true, preventScrollReset: true })
  }, [unknown, setSp])
  if (!name) return null
  return (
    <span className="map-county-open" data-map-county={county ?? undefined}>
      <strong>{name}</strong>{' '}
      <button type="button" className="map-drill-back" onClick={() => open(null)}>
        Show all of {STATE_CODE_TO_NAME[stateCode] ?? stateCode}
      </button>
    </span>
  )
}

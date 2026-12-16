import { useEffect, useMemo, useState } from 'react'
import { TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import { feature } from 'topojson-client'
import { LOCATIONS_COUNTY_FILL } from '../home/locationsLayer'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { isStreetMap, stateShapes } from './clusterMapMath'

/** us-atlas in longitude and latitude (the Albers files the SVG maps use can't be drawn on Leaflet). */
const STATES_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json'
const COUNTIES_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'

interface AtlasShape {
  id?: string | number
}
interface Atlas {
  objects: { states: { geometries: AtlasShape[] }; counties?: { geometries: AtlasShape[] } }
}

/** topojson-client has no types here (`types/geo-untyped.d.ts`): the chosen shapes as GeoJSON. */
const asGeo = (topo: Atlas, geometries: AtlasShape[]) => feature(topo, { type: 'GeometryCollection', geometries }) as GeoJSON.FeatureCollection

async function fetchAtlas(url: string): Promise<Atlas> {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`map shapes ${r.status}`)
  return (await r.json()) as Atlas
}

/**
 * The base of a clustered locations map (#4023, owner: "show the state level shaded maps unless we are truly at street
 * level in all of the tabs"): the states nationally, or the state's counties, as plain shaded shapes in the same fills as
 * the data center locations map, until street level (`STREET_MAP_ZOOM`), where the road map takes over. If the shapes
 * can't be loaded, or the atlas has none for the place, the road map shows at every zoom, so the map is never blank.
 */
export default function AreaBasemap({ stateCode, credit, onStreet }: { stateCode: string | null; credit: string; onStreet?: (street: boolean) => void }) {
  const map = useMap()
  const [zoom, setZoom] = useState(() => map.getZoom())
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) })
  const url = stateCode ? COUNTIES_TOPO : STATES_TOPO
  const q = useQuery({ queryKey: ['us-atlas-lonlat', url], queryFn: () => fetchAtlas(url), staleTime: Infinity, retry: 1 })
  const areas = useMemo(() => {
    if (!q.data) return null
    const { states, counties } = q.data.objects
    return stateCode ? stateShapes(counties?.geometries ?? [], stateCode) : states.geometries
  }, [q.data, stateCode])
  // A place the atlas doesn't draw (Guam and other territories) gets the road map too.
  const street = isStreetMap(zoom) || q.isError || areas?.length === 0
  useEffect(() => onStreet?.(street), [street, onStreet])

  useEffect(() => {
    if (street || !q.data || !areas) return
    const topo = q.data
    const fill = stateCode ? LOCATIONS_COUNTY_FILL : HOUSE_THEME.neutral
    const group = L.layerGroup()
    L.geoJSON(asGeo(topo, areas), {
      attribution: credit,
      // Hovering a county says its name, since there are no road map labels to place it by.
      interactive: Boolean(stateCode),
      style: { fillColor: fill, fillOpacity: 1, color: '#ffffff', weight: 1, className: 'area-shape' },
      onEachFeature: (f, layer) => {
        const name = (f.properties as { name?: string } | null)?.name
        if (stateCode && name) layer.bindTooltip(name, { sticky: true })
      },
    }).addTo(group)
    if (stateCode)
      L.geoJSON(asGeo(topo, stateShapes(topo.objects.states.geometries, stateCode)), {
        interactive: false,
        style: { fill: false, color: '#44403c', weight: 1.6 },
      }).addTo(group)
    group.addTo(map)
    return () => {
      group.remove()
    }
  }, [map, q.data, areas, street, stateCode, credit])

  if (!street) return null
  return (
    <TileLayer
      attribution={`&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · ${credit}`}
      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
    />
  )
}

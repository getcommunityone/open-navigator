import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { fetchEntertainmentLocations, type EntertainmentLocations, type LocationPoint } from '../../api/entertainmentLocations'
import { venuePlace, venuePopupHtml } from '../../lib/venuePopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { PARK_COLOR, PARK_INK, VENUE_COLOR, venueGroup, type VenueGroup } from './venueColor'
import AreaBasemap from './AreaBasemap'
import type { StreetFocus } from './pointLayers'
import { STREET_MAP_ZOOM, countLabel, mergeClose, paddedBbox, stateShapes } from './clusterMapMath'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon as roundCluster, pinIcon as roundPin } from './clusterMap'
import { STATES_TOPO, asGeo, atlasKey, fetchAtlas } from './stateAtlas'

/**
 * Music venues, arenas and parks on a Leaflet map (#3978), grouped on the server by kind like the health center layer.
 *
 * The map asks `GET /api/entertainment/locations` for its visible box (padded) at its zoom and draws what comes back: a
 * numbered bubble per grid cell and kind, or a pin where a cell holds one place. Venues are round and dark, parks square
 * and amber, and a bubble never mixes the two. A bubble zooms in; a pin opens the place's name, kind, town and source.
 * Lazy-loaded with its frame.
 */

const CREDIT = 'venues and parks: <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>'
const COLOR: Record<VenueGroup, string> = { venue: VENUE_COLOR, park: PARK_COLOR }
const MIN_GAP_PX = 48
/** The API's street-level zoom: from here every place comes back on its own (`INDIVIDUAL_ZOOM` in the route). */
const INDIVIDUAL_ZOOM = 15

/** A square pin, for a park. The folio theme squares corners anyway; the class keeps the round pins round. */
function squarePin(fill: string, size = 12): L.DivIcon {
  return L.divIcon({
    className: '',
    html: `<span style="display:block;width:${size}px;height:${size}px;background:${fill};border:2px solid #ffffff;box-shadow:0 0 0 1px rgba(0,0,0,0.3)"></span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 1],
  })
}

/** A square numbered bubble, for a group of parks. */
function squareCluster(count: number, fill: string): L.DivIcon {
  const size = count < 10 ? 30 : count < 100 ? 36 : count < 1000 ? 42 : 48
  return L.divIcon({
    className: '',
    html:
      `<div style="display:flex;align-items:center;justify-content:center;width:${size}px;height:${size}px;color:${PARK_INK};` +
      `font-size:12px;font-weight:700;background:${fill};border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35)">${countLabel(count)}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  })
}

const pinFor = (g: VenueGroup) => (g === 'park' ? squarePin(COLOR.park) : roundPin(COLOR.venue, '#ffffff', 12))
const clusterFor = (g: VenueGroup, count: number) => (g === 'park' ? squareCluster(count, COLOR.park) : roundCluster(count, COLOR.venue))
const groupWords = (g: VenueGroup, n: number) => (g === 'park' ? (n === 1 ? 'park' : 'parks') : n === 1 ? 'venue' : 'venues')

function viewOf(map: L.Map): { bbox: readonly [number, number, number, number]; zoom: number } {
  const b = map.getBounds()
  return { bbox: paddedBbox({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() }), zoom: Math.floor(map.getZoom()) }
}

function ServerClusters({ stateCode, onData }: { stateCode: string | null; onData: (d: EntertainmentLocations | undefined, failed: boolean) => void }) {
  const map = useMap()
  const [view, setView] = useState(() => viewOf(map))
  useMapEvents({ moveend: () => setView(viewOf(map)) })
  const q = useQuery({
    queryKey: ['entertainment-locations', stateCode, view.zoom, view.bbox.join(',')],
    queryFn: () => fetchEntertainmentLocations({ bbox: view.bbox, zoom: view.zoom, state: stateCode }),
    staleTime: 10 * 60_000,
    retry: 1,
    placeholderData: keepPreviousData,
  })
  useEffect(() => onData(q.data, q.isError), [q.data, q.isError, onData])
  useEffect(() => {
    const d = q.data
    if (!d) return
    const layer = L.layerGroup()
    // Each kind merges on its own, so a bubble never mixes venues and parks.
    for (const g of ['venue', 'park'] as const) {
      const located = [
        ...d.clusters.filter((c) => venueGroup(c.location_kind) === g).map((c) => ({ c, pt: null as LocationPoint | null })),
        ...d.points.filter((pt) => venueGroup(pt.location_kind) === g).map((pt) => ({ c: { lat: pt.lat, lon: pt.lon, count: 1 }, pt })),
      ].map(({ c, pt }) => {
        const p = map.latLngToLayerPoint([c.lat, c.lon])
        return { x: p.x, y: p.y, lat: c.lat, lon: c.lon, count: c.count, item: pt }
      })
      const placed = d.zoom >= INDIVIDUAL_ZOOM ? located : mergeClose(located, MIN_GAP_PX)
      for (const p of placed) {
        const pt = p.item
        if (p.count === 1 && pt) {
          const where = venuePlace(pt)
          const m = L.marker([pt.lat, pt.lon], { icon: pinFor(g), zIndexOffset: g === 'venue' ? 1000 : 0, keyboard: false, title: `${pt.name}, ${pt.kind_label}${where ? `, ${where}` : ''}` })
          m.bindPopup(() => venuePopupHtml(pt), MAP_POPUP_OPTIONS)
          layer.addLayer(m)
        } else {
          const m = L.marker([p.lat, p.lon], { icon: clusterFor(g, p.count), zIndexOffset: g === 'venue' ? 1000 : 0, title: `${p.count.toLocaleString('en-US')} ${groupWords(g, p.count)}`, keyboard: false })
          if (d.zoom >= INDIVIDUAL_ZOOM) m.bindTooltip(`${p.count.toLocaleString('en-US')} ${groupWords(g, p.count)} at this one spot`)
          else m.on('click', () => map.setView([p.lat, p.lon], Math.min(map.getZoom() + 2, MAP_LIMITS.maxZoom)))
          layer.addLayer(m)
        }
      }
    }
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, q.data, view])
  return null
}

const BOX = { height: 'min(70vh, 560px)', width: '100%' } as const

function Status({ kind, children }: { kind: 'loading' | 'error' | 'empty'; children: ReactNode }) {
  return (
    <div style={BOX} className={`health-map health-map--${kind}`} role={kind === 'error' ? 'alert' : 'status'} aria-live="polite" data-venue-status={kind}>
      {children}
    </div>
  )
}

/** A state's bounds from its shape in the atlas the base map loads anyway, so the map opens fitted to the state. */
function useStateBounds(stateCode: string | null) {
  const q = useQuery({ queryKey: atlasKey(STATES_TOPO), queryFn: () => fetchAtlas(STATES_TOPO), staleTime: Infinity, retry: 1, enabled: !!stateCode })
  const bounds = useMemo(() => {
    if (!stateCode) return US_BOUNDS
    if (!q.data) return null
    const shapes = stateShapes(q.data.objects.states.geometries, stateCode)
    if (shapes.length === 0) return null
    const b = L.geoJSON(asGeo(q.data, shapes)).getBounds()
    return b.isValid() ? b : null
  }, [stateCode, q.data])
  // A state the atlas can't place still gets a map: the country, so the dots are never hidden behind an error.
  return { bounds: bounds ?? (stateCode && (q.isError || q.data) ? US_BOUNDS : null), pending: !!stateCode && q.isPending }
}

export default function VenueClusterMap({ stateCode = null, scopeLabel, onStreet, focus = null, height = BOX.height }: { stateCode?: string | null; scopeLabel: string; /** #3978: open on this spot (a mark clicked on the state's shapes) instead of the whole state. */ focus?: StreetFocus | null; height?: string; onStreet?: (street: boolean) => void }) {
  const sb = useStateBounds(stateCode)
  const [data, setData] = useState<{ d: EntertainmentLocations | undefined; failed: boolean }>({ d: undefined, failed: false })
  const onData = useMemo(
    () => (d: EntertainmentLocations | undefined, failed: boolean) => {
      setData({ d, failed })
    },
    [],
  )

  if (sb.pending || !sb.bounds) return <Status kind="loading">Loading venues and parks for {scopeLabel}…</Status>

  const d = data.d
  const unavailable = !!d && !d.available
  const none = !!d && d.available && d.clusters.length === 0 && d.points.length === 0
  return (
    <div style={{ ...BOX, height, position: 'relative' }} className="health-map" data-venue-map={stateCode ? 'state' : 'national'} role="region" aria-label={`Map of music venues and parks, ${scopeLabel}`}>
      <MapContainer bounds={sb.bounds} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#ffffff' }}>
        <AreaBasemap stateCode={stateCode} credit={CREDIT} onStreet={onStreet} />
        <ServerClusters stateCode={stateCode} onData={onData} />
        <FitAndFloor bounds={sb.bounds} maxZoom={STREET_MAP_ZOOM - 1} slack={stateCode ? 1 : 0} focus={focus} />
      </MapContainer>
      {(!d || data.failed || unavailable || none) && (
        <div className="health-map__overlay" role={data.failed ? 'alert' : 'status'} aria-live="polite" data-venue-status={data.failed ? 'error' : unavailable || none ? 'empty' : 'loading'} style={{ position: 'absolute', top: 8, left: '50%', transform: 'translateX(-50%)', zIndex: 500, background: '#fff', padding: '4px 10px', borderRadius: 6, boxShadow: '0 1px 4px rgba(0,0,0,0.25)', fontSize: 13 }}>
          {data.failed
            ? 'Venues and parks could not be loaded right now.'
            : unavailable
              ? 'Venues and parks are not loaded yet.'
              : none
                ? `No venues or parks are mapped in this part of ${scopeLabel}.`
                : `Loading venues and parks for ${scopeLabel}…`}
        </div>
      )}
    </div>
  )
}

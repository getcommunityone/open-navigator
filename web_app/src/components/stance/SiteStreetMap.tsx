import { useEffect, useMemo, useRef } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon, guardWhileOffMap, pinIcon, toBounds } from './clusterMap'
import { boxOf, sitePopupHtml } from './clusterMapMath'
import { CLUSTER_FILL, SITE_STYLE, drawableSites, type MapSite } from './siteMarkers'

/**
 * Data center sites on a street map (#2279), drilled in place like the Data explorer's place map: numbered round bubbles
 * that split as you zoom, round pins coloured by status down to street level, and a popup with each site's name,
 * operator, status, place and source. Opening a pin reports its id (the page keeps it in `?site=`), and a `focusSiteId`
 * opens that site zoomed in, so a shared link lands on it. Clicking the map never leaves the page.
 */

function Sites({ sites, focusSiteId, onOpenSite }: { sites: ReturnType<typeof drawableSites>; focusSiteId: string | null; onOpenSite?: (id: string | null) => void }) {
  const map = useMap()
  const groupRef = useRef<L.MarkerClusterGroup | null>(null)
  const markersRef = useRef<Map<string, L.Marker>>(new Map())
  const openRef = useRef(onOpenSite)
  openRef.current = onOpenSite

  useEffect(() => {
    const group = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      iconCreateFunction: (cluster) => clusterIcon(cluster.getChildCount(), CLUSTER_FILL),
    })
    guardWhileOffMap(group)
    const markers = new Map<string, L.Marker>()
    for (const s of sites) {
      const st = SITE_STYLE[s.status]
      const m = L.marker([s.latitude, s.longitude], { icon: pinIcon(st.fill, st.stroke, 14), title: s.name })
      m.bindPopup(
        () => sitePopupHtml({ name: s.name, operator: s.operator, status: s.status, city: s.city ?? null, address: s.address ?? null, stateCode: s.stateCode ?? null, sourceName: s.sourceName, sourceUrl: s.sourceUrl ?? null }),
        MAP_POPUP_OPTIONS,
      )
      m.on('popupopen', () => openRef.current?.(s.id))
      m.on('popupclose', () => openRef.current?.(null))
      markers.set(s.id, m)
    }
    map.addLayer(group)
    group.addLayers([...markers.values()])
    groupRef.current = group
    markersRef.current = markers
    return () => {
      // A rebuild isn't the reader closing a site: drop the handlers before the popup closes with its layer.
      for (const m of markers.values()) m.off('popupclose').off('popupopen')
      map.removeLayer(group)
      groupRef.current = null
    }
  }, [map, sites])

  // A linked site (`?site=`): zoom to it at street level and open its popup.
  useEffect(() => {
    if (!focusSiteId) return
    const m = markersRef.current.get(focusSiteId)
    const g = groupRef.current
    if (!m || !g || m.isPopupOpen()) return
    // After the first fit has settled (the map is ready and this frame's layout done).
    let live = true
    map.whenReady(() => {
      window.setTimeout(() => {
        if (live && groupRef.current === g && !m.isPopupOpen()) g.zoomToShowLayer(m, () => m.openPopup())
      }, 0)
    })
    return () => {
      live = false
    }
  }, [map, focusSiteId, sites])
  return null
}

export default function SiteStreetMap({
  sites,
  scopeLabel,
  focusSiteId = null,
  onOpenSite,
}: {
  sites: readonly MapSite[]
  scopeLabel: string
  focusSiteId?: string | null
  onOpenSite?: (id: string | null) => void
}) {
  const drawn = useMemo(() => drawableSites(sites), [sites])
  const bounds = useMemo(() => {
    const b = boxOf(drawn.map((s) => [s.latitude, s.longitude] as const))
    return b ? toBounds(b) : US_BOUNDS
  }, [drawn])
  if (!drawn.length) {
    return (
      <p className="stance-note" role="status" data-site-street-map="empty">
        No data center sites are mapped for {scopeLabel} yet.
      </p>
    )
  }
  return (
    <div
      className="site-street-map"
      data-site-street-map=""
      role="region"
      aria-label={`Street map of ${drawn.length.toLocaleString('en-US')} data center sites, ${scopeLabel}. Numbers are sites close together; zoom in or click one to see each site.`}
      style={{ height: 'min(70vh, 560px)', width: '100%' }}
    >
      <MapContainer bounds={US_BOUNDS} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {/* Fit first, so a linked site's zoom isn't undone by the fit. */}
        <FitAndFloor bounds={bounds} maxZoom={12} />
        <Sites sites={drawn} focusSiteId={focusSiteId} onOpenSite={onOpenSite} />
      </MapContainer>
    </div>
  )
}

import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, useMap, useMapEvents } from 'react-leaflet'
import { useQueryClient } from '@tanstack/react-query'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import { helpSitePopupHtml, isHelpSite } from '../../lib/helpSitePopup'
import { MAP_POPUP_OPTIONS } from '../../lib/mapPopup'
import { FitAndFloor, MAP_LIMITS, US_BOUNDS, clusterIcon, guardWhileOffMap, toBounds } from './clusterMap'
import { boxOf, sitePopupHtml } from './clusterMapMath'
import SpotMarks, { StreetTiles } from './SpotLayer'
import type { StreetFocus } from './pointLayers'
import { CLUSTER_FILL, drawableSites, type MapSite } from './siteMarkers'
import { fetchDataCenterSiteStructure, type DataCenterSiteStructure } from '../../api/dataCenters'
import { CLUSTER_MIN, FOCUS_ZOOM, PIN_HEAD_Y, PIN_H, PIN_W, sitePinHtml, labelsShown, labelsToKeep, labelPriority, outlineStyle, outlinesShown, outlinesToFetch, type LabelBox } from './siteStreet'

/**
 * Data center sites on a street map (#2279), drilled in place like the Data explorer's place map: numbered round bubbles
 * that split as you zoom, round pins coloured by status down to street level, and a popup with each site's name,
 * operator, status, place and source. Opening a pin reports its id (the page keeps it in `?site=`), and a `focusSiteId`
 * opens that site zoomed in, so a shared link lands on it. Clicking the map never leaves the page.
 *
 * #2563: the home map's street drill. Each pin is the county map's diamond, with the site's name beside it from
 * `LABEL_ZOOM`; from `OUTLINE_ZOOM` the matched building outline (USA Structures) is drawn for the sites in view that
 * have one, fetched one site at a time and capped (`OUTLINE_CAP`), never the whole table. `fitSites` frames the view on
 * the sites the reader clicked; the rest of the state's sites stay on the map around them.
 */

const siteIcon = (site: Pick<MapSite, 'status' | 'hasStructure'>) =>
  // #2886: the tip is the anchor; the name sits beside the head.
  L.divIcon({ className: 'site-diamond-icon', html: sitePinHtml(site), iconSize: [PIN_W, PIN_H], iconAnchor: [PIN_W / 2, PIN_H - 1], popupAnchor: [0, -PIN_H], tooltipAnchor: [PIN_W / 2 - 2, PIN_HEAD_Y - PIN_H + 1] })

function Sites({ sites, focusSiteId, onOpenSite, onPickSite }: { sites: ReturnType<typeof drawableSites>; focusSiteId: string | null; onOpenSite?: (id: string | null) => void; onPickSite?: (site: MapSite) => void }) {
  const map = useMap()
  const groupRef = useRef<L.MarkerClusterGroup | null>(null)
  const markersRef = useRef<Map<string, L.Marker>>(new Map())
  const openRef = useRef(onOpenSite)
  openRef.current = onOpenSite
  const pickRef = useRef(onPickSite)
  pickRef.current = onPickSite
  const picks = Boolean(onPickSite)

  useEffect(() => {
    const group = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      iconCreateFunction: (cluster) => clusterIcon(cluster.getChildCount(), CLUSTER_FILL, CLUSTER_MIN),
    })
    guardWhileOffMap(group)
    const markers = new Map<string, L.Marker>()
    for (const s of sites) {
      const m = L.marker([s.latitude, s.longitude], { icon: siteIcon(s), title: s.name })
      // The name beside the pin; the wrapper's `site-labels-on` class shows it only when zoomed in (LABEL_ZOOM).
      // A job center's or shelter's name opens its details too.
      const help = isHelpSite(s)
      m.bindTooltip(s.name, { permanent: true, direction: 'right', className: 'site-name-label', interactive: help })
      if (help) {
        // Its details open at the pin: the page's card is in another column, often off screen.
        m.bindPopup(() => helpSitePopupHtml(s), MAP_POPUP_OPTIONS)
      } else if (picks) {
        // #2813: the page shows the site card instead (capacity, sources, the view from above); no popup as well.
        // #2831: the click also brings the map down onto the site, so closing the popup leaves the reader at the building.
        m.on('click', () => {
          map.flyTo([s.latitude, s.longitude], Math.max(map.getZoom(), FOCUS_ZOOM), { duration: 0.6 })
          pickRef.current?.(s)
        })
      } else {
        m.bindPopup(
          () => sitePopupHtml({ name: s.name, operator: s.operator, status: s.status, city: s.city ?? null, address: s.address ?? null, addressApproximate: s.addressApproximate ?? null, addressSource: s.addressSource ?? null, stateCode: s.stateCode ?? null, sourceName: s.sourceName, sourceUrl: s.sourceUrl ?? null }),
          MAP_POPUP_OPTIONS,
        )
        m.on('popupopen', () => openRef.current?.(s.id))
        m.on('popupclose', () => openRef.current?.(null))
      }
      markers.set(s.id, m)
    }
    map.addLayer(group)
    group.addLayers([...markers.values()])
    groupRef.current = group
    markersRef.current = markers
    return () => {
      // A rebuild isn't the reader closing a site: drop the handlers before the popup closes with its layer.
      for (const m of markers.values()) m.off('popupclose').off('popupopen').off('click')
      map.removeLayer(group)
      groupRef.current = null
    }
  }, [map, sites, picks])

  // #2812: names that would overlap on screen: the higher-ranked one stays, the other is hidden (its pin stays) until a zoom
  // gives it room. Measured from the drawn tooltips, so only the pins outside a cluster take part.
  useEffect(() => {
    const byId = new Map(sites.map((s) => [s.id, s]))
    let timer: number | undefined
    const run = () => {
      const origin = map.getContainer().getBoundingClientRect()
      const els: { id: string; el: HTMLElement }[] = []
      const boxes: LabelBox[] = []
      for (const [id, m] of markersRef.current) {
        const el = m.getTooltip()?.getElement()
        if (!el || !el.isConnected) continue
        el.classList.remove('site-name-collide')
        const r = el.getBoundingClientRect()
        if (!r.width) continue
        els.push({ id, el })
        const site = byId.get(id)
        boxes.push({ id, x: r.left - origin.left, y: r.top - origin.top, w: r.width, h: r.height, priority: site ? labelPriority(site) : 4 })
      }
      const keep = labelsToKeep(boxes)
      for (const { id, el } of els) if (!keep.has(id)) el.classList.add('site-name-collide')
    }
    const later = () => {
      window.clearTimeout(timer)
      timer = window.setTimeout(run, 60)
    }
    map.on('zoomend moveend layeradd layerremove', later)
    later()
    return () => {
      window.clearTimeout(timer)
      map.off('zoomend moveend layeradd layerremove', later)
    }
  }, [map, sites, picks])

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

/** Reports the zoom, so the wrapper can show or hide the names. */
function ZoomWatch({ onZoom }: { onZoom: (z: number) => void }) {
  const map = useMapEvents({ zoomend: () => onZoom(map.getZoom()) })
  useEffect(() => onZoom(map.getZoom()), [map, onZoom])
  return null
}

/** The matched building outlines for the sites in view, at street zoom (#2563). */
function Outlines({ sites, onCount, onPickSite }: { sites: ReturnType<typeof drawableSites>; onCount?: (n: number) => void; onPickSite?: (site: MapSite) => void }) {
  const map = useMap()
  const pickRef = useRef(onPickSite)
  pickRef.current = onPickSite
  const qc = useQueryClient()
  const layer = useRef<L.LayerGroup>(L.layerGroup())
  const drawn = useRef<Map<string, L.GeoJSON>>(new Map())
  const asked = useRef<Set<string>>(new Set())
  const byId = useMemo(() => new Map(sites.map((s) => [s.id, s])), [sites])
  useEffect(() => {
    const group = layer.current
    const refresh = () => {
      const z = map.getZoom()
      if (!outlinesShown(z)) {
        map.removeLayer(group)
        return
      }
      if (!map.hasLayer(group)) group.addTo(map)
      const b = map.getBounds()
      const want = outlinesToFetch(sites, [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], z, asked.current)
      for (const id of want) {
        asked.current.add(id)
        qc.fetchQuery({ queryKey: ['data-centers', 'site-structure', id], queryFn: () => fetchDataCenterSiteStructure(id), staleTime: Infinity, retry: 0 })
          .then((st: DataCenterSiteStructure) => {
            const site = byId.get(id)
            if (!site || drawn.current.has(id) || !st?.footprint) return
            const g = L.geoJSON(st.footprint as never, { style: outlineStyle(), interactive: true })
            if (pickRef.current) g.on('click', () => pickRef.current?.(site))
            else g.bindPopup(() => sitePopupHtml({ name: site.name, operator: site.operator, status: site.status, city: site.city ?? null, address: site.address ?? null, addressApproximate: site.addressApproximate ?? null, addressSource: site.addressSource ?? null, stateCode: site.stateCode ?? null, sourceName: site.sourceName, sourceUrl: site.sourceUrl ?? null }), MAP_POPUP_OPTIONS)
            g.addTo(group)
            drawn.current.set(id, g)
            onCount?.(drawn.current.size)
          })
          .catch(() => {}) // no outline: the site keeps its pin
      }
    }
    map.on('moveend zoomend', refresh)
    refresh()
    return () => {
      map.off('moveend zoomend', refresh)
      map.removeLayer(group)
    }
  }, [map, qc, sites, byId, onCount])
  return null
}

export default function SiteStreetMap({
  sites,
  scopeLabel,
  focusSiteId = null,
  onOpenSite,
  fitSites,
  centreSiteId = null,
  focus = null,
  onOutlineCount,
  onPickSite,
  height = 'min(70vh, 560px)',
}: {
  sites: readonly MapSite[]
  scopeLabel: string
  focusSiteId?: string | null
  onOpenSite?: (id: string | null) => void
  /** #2563: frame the first view on these sites (the cluster the reader clicked); all `sites` stay drawn. */
  fitSites?: readonly MapSite[]
  /** #2563: open centred on this site at street zoom, without opening its popup (its name and outline show). */
  centreSiteId?: string | null
  /** #5639: open on this spot (an address the reader pinned) instead of on the sites. */
  focus?: StreetFocus | null
  onOutlineCount?: (n: number) => void
  /** #2813: a pin or building click hands the site to the page (its site card) instead of opening a popup. */
  onPickSite?: (site: MapSite) => void
  height?: string
}) {
  const drawn = useMemo(() => drawableSites(sites), [sites])
  const framed = useMemo(() => (fitSites?.length ? drawableSites(fitSites) : drawn), [fitSites, drawn])
  const centre = centreSiteId ? drawn.find((s) => s.id === centreSiteId) ?? null : null
  const bounds = useMemo(() => {
    const b = boxOf(framed.map((s) => [s.latitude, s.longitude] as const))
    return b ? toBounds(b) : US_BOUNDS
  }, [framed])
  const [zoom, setZoom] = useState(0)
  const noun = drawn.every((s) => s.status === 'job_center') ? 'job centers' : drawn.every((s) => s.status === 'shelter') ? 'shelters' : 'data center sites'
  if (!drawn.length) {
    return (
      <p className="stance-note" role="status" data-site-street-map="empty">
        No data center sites are mapped for {scopeLabel} yet.
      </p>
    )
  }
  return (
    <div
      className={`site-street-map${labelsShown(zoom) ? ' site-labels-on' : ''}`}
      data-site-street-map=""
      data-zoom={zoom}
      role="region"
      aria-label={`Street map of ${drawn.length.toLocaleString('en-US')} ${noun}, ${scopeLabel}. Numbers are sites close together; zoom in or click one to see each site.`}
      style={{ height, width: '100%' }}
    >
      <MapContainer bounds={US_BOUNDS} {...MAP_LIMITS} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <StreetTiles />
        <SpotMarks />
        {/* Fit first, so a linked site's zoom isn't undone by the fit. */}
        {/* #2563: a clicked cluster opens framed on its sites (up to street zoom); a single site opens on its building. Either
            way the reader can zoom back out to the state (slack). */}
        <FitAndFloor bounds={centre ? toBounds([centre.latitude, centre.longitude, centre.latitude, centre.longitude]) : bounds} maxZoom={centre ? FOCUS_ZOOM : fitSites?.length ? 16 : 12} slack={fitSites?.length || centre || focus ? 8 : 1} focus={focus} />
        <ZoomWatch onZoom={setZoom} />
        <Sites sites={drawn} focusSiteId={focusSiteId ?? (centre && isHelpSite(centre) ? centre.id : null)} onOpenSite={onOpenSite} onPickSite={onPickSite} />
        <Outlines sites={drawn} onCount={onOutlineCount} onPickSite={onPickSite} />
      </MapContainer>
    </div>
  )
}

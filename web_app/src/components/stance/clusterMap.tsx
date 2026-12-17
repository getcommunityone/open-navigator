import { useEffect } from 'react'
import { useMap } from 'react-leaflet'
import L from 'leaflet'
import { MIN_ZOOM, US_BOX, US_MAX_BOX, countLabel, floorZoom } from './clusterMapMath'

/**
 * Shared pieces of the story maps' Leaflet point layers (#2279): license plate reader cameras and data center sites. They
 * work like the Data explorer's place map (`PlaceClusterMap`): round numbered bubbles where points crowd, splitting as you
 * zoom, round pins down to street level, a popup per pin. The map never zooms out past the country, nor more than one
 * step past the view it opened on, so the reader can't lose the points in a world map.
 */

const box = (b: readonly [number, number, number, number]) => L.latLngBounds([b[0], b[1]], [b[2], b[3]])
export const US_MAX_BOUNDS = box(US_MAX_BOX)
export const US_BOUNDS = box(US_BOX)
export const toBounds = box

/**
 * A round pin. The folio theme squares every corner, so the shape comes from the `map-pin-round` class it exempts
 * (`styles/folio.css`), not only the inline radius.
 */
export function pinIcon(fill: string, ring = '#ffffff', size = 12): L.DivIcon {
  return L.divIcon({
    className: 'map-pin-round',
    html: `<span class="map-pin-round" style="display:block;width:${size}px;height:${size}px;border-radius:9999px;background:${fill};border:2px solid ${ring};box-shadow:0 0 0 1px rgba(0,0,0,0.3)"></span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 1],
  })
}

/** A round numbered bubble, sized by its count, as on the Data explorer's place map. */
export function clusterIcon(count: number, fill: string, minSize = 32): L.DivIcon {
  const size = Math.max(minSize, count < 10 ? 32 : count < 100 ? 38 : count < 1000 ? 44 : 50)
  return L.divIcon({
    className: 'map-pin-round',
    html:
      `<div class="map-pin-round" style="display:flex;align-items:center;justify-content:center;width:${size}px;height:${size}px;` +
      `border-radius:9999px;color:#fff;font-size:12px;font-weight:700;background:${fill};` +
      `border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35)">${countLabel(count)}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  })
}

/**
 * Fit the map to `bounds`, then keep the reader from zooming out more than `slack` steps past it (#2279). The zoom is
 * computed, not read back after `fitBounds`, which animates and would still report the old zoom.
 */
export function FitAndFloor({ bounds, maxZoom = 12, slack = 1, focus = null }: { bounds: L.LatLngBounds; maxZoom?: number; slack?: number; /** #3978: open here instead; the zoom-out limit still comes from `bounds`. */ focus?: { lat: number; lon: number; zoom: number } | null }) {
  const map = useMap()
  useEffect(() => {
    map.setMinZoom(MIN_ZOOM)
    const z = Math.min(maxZoom, map.getBoundsZoom(bounds, false, L.point(40, 40)))
    if (focus) map.setView([focus.lat, focus.lon], focus.zoom, { animate: false })
    else map.setView(bounds.getCenter(), z, { animate: false })
    map.setMinZoom(floorZoom(z, slack))
  }, [map, bounds, maxZoom, slack, focus])
  return null
}

/** The map options every story point map shares: stops at the country's edge, never below zoom 3, street level at 18. */
export const MAP_LIMITS = { minZoom: MIN_ZOOM, maxZoom: 18, maxBounds: US_MAX_BOUNDS, maxBoundsViscosity: 1, zoomSnap: 0.25 } as const

/** Internals the chunked addLayers loop calls with the map (leaflet.markercluster 1.5); not public API. */
interface ClusterInternals {
  _map: L.Map | null
  _addLayer: (...a: unknown[]) => void
  _refreshClustersIcons: () => void
  _topClusterLevel: { _recursivelyAddChildrenToMap: (...a: unknown[]) => void }
  options: { chunkProgress?: (processed: number, total: number, elapsed: number) => void }
}

/**
 * A group whose map is gone (removed mid-load) skips the rest of its chunked load instead of reading a null map: each
 * marker add is skipped, and the final placement (run right after the last progress report) does nothing.
 */
export function guardWhileOffMap(group: L.MarkerClusterGroup) {
  const g = group as unknown as ClusterInternals
  const add = g._addLayer
  g._addLayer = function (this: ClusterInternals, ...a: unknown[]) {
    if (this._map) add.apply(this, a)
  }
  g.options.chunkProgress = (processed, total) => {
    if (processed < total || g._map) return
    g._refreshClustersIcons = () => {}
    g._topClusterLevel._recursivelyAddChildrenToMap = () => {}
  }
}


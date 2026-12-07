// Minimal ambient declarations for the `leaflet.markercluster` plugin.
// The upstream @types/leaflet.markercluster package can't be installed in this
// environment (read-only node_modules/@types), so we declare just the slice of
// the API we use. The plugin augments the global `L` namespace at runtime.
import 'leaflet'

declare module 'leaflet' {
  interface MarkerClusterGroupOptions extends L.LayerOptions {
    showCoverageOnHover?: boolean
    zoomToBoundsOnClick?: boolean
    spiderfyOnMaxZoom?: boolean
    removeOutsideVisibleBounds?: boolean
    chunkedLoading?: boolean
    /** Called after each chunk of a chunked addLayers (processed, total, elapsed ms). */
    chunkProgress?: (processed: number, total: number, elapsed: number) => void
    maxClusterRadius?: number | ((zoom: number) => number)
    iconCreateFunction?: (cluster: MarkerCluster) => L.Icon | L.DivIcon
  }

  interface MarkerCluster extends L.Marker {
    getChildCount(): number
    getAllChildMarkers(): L.Marker[]
  }

  interface MarkerClusterGroup extends L.FeatureGroup {
    addLayer(layer: L.Layer): this
    addLayers(layers: L.Layer[]): this
    /** Zooms and spiderfies until the marker is visible, then calls back (#2279). */
    zoomToShowLayer(layer: L.Layer, callback?: () => void): void
    removeLayers(layers: L.Layer[]): this
    clearLayers(): this
  }

  function markerClusterGroup(
    options?: MarkerClusterGroupOptions,
  ): MarkerClusterGroup
}

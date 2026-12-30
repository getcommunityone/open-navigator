import { useContext, useEffect, useRef } from 'react'
import { TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import { COUNTY_LINE, SPOT_COLOR, SpotContext, ZIP_LINE } from './spot'

const STREETS = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
/** Esri's pictures from above: no key, broad cover, credit required. */
const SATELLITE = 'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'

/** The streets, or the picture from above when a reader looking around a pinned address asks for it. */
export function StreetTiles({ credit }: { credit?: string }) {
  const view = useContext(SpotContext)
  const satellite = view?.satellite ?? false
  const noTiles = useRef(view?.onNoTiles)
  noTiles.current = view?.onNoTiles
  const seen = useRef({ ok: 0, failed: 0 })
  useEffect(() => {
    seen.current = { ok: 0, failed: 0 }
  }, [satellite])
  const events = useRef({
    tileload: () => void seen.current.ok++,
    tileerror: () => {
      if (++seen.current.failed > 6 && seen.current.ok === 0) noTiles.current?.()
    },
  })
  const by = satellite ? 'Imagery &copy; <a href="https://www.esri.com/">Esri</a>, Maxar, Earthstar Geographics' : '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  return <TileLayer key={satellite ? 'satellite' : 'streets'} attribution={credit ? `${by} · ${credit}` : by} url={satellite ? SATELLITE : STREETS} eventHandlers={events.current} />
}

const pin = () =>
  L.divIcon({
    className: 'spot-pin',
    html: `<svg width="30" height="40" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 39C15 39 28 24 28 14.5A13 13 0 0 0 2 14.5C2 24 15 39 15 39Z" fill="${SPOT_COLOR}" stroke="#fff" stroke-width="2"/><circle cx="15" cy="14.5" r="5" fill="#fff"/></svg>`,
    iconSize: [30, 40],
    iconAnchor: [15, 39],
    tooltipAnchor: [0, -36],
  })

/** The reader's pinned address or town (#5639), over whatever the street map around it draws, with the outlines they ask for. */
export default function SpotMarks() {
  const map = useMap()
  const view = useContext(SpotContext)
  const { spot, county, zips } = view ?? {}
  useEffect(() => {
    if (!spot) return
    const m = L.marker([spot.lat, spot.lon], { icon: pin(), zIndexOffset: 2000, keyboard: false, alt: spot.kind === 'address' ? 'Pinned address' : 'Pinned place' })
    // The label came from a search, so it goes in as text, never as HTML.
    const words = document.createElement('span')
    words.textContent = spot.label
    m.bindTooltip(words, { direction: 'top' }).addTo(map)
    return () => {
      m.remove()
    }
  }, [map, spot])
  useEffect(() => {
    if (!county) return
    const layer = L.geoJSON(county, { interactive: false, style: { color: COUNTY_LINE, weight: 2.5, dashArray: '6 4', fill: false } }).addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, county])
  useEffect(() => {
    if (!zips?.length) return
    const layer = L.geoJSON([...zips], {
      interactive: false,
      style: { color: ZIP_LINE, weight: 1.25, fillColor: ZIP_LINE, fillOpacity: 0.05 },
      onEachFeature: (f, shape) => {
        const zip = String(f.id ?? '')
        if (/^\d{5}$/.test(zip)) shape.bindTooltip(zip, { permanent: true, direction: 'center', className: 'zcta-outline-label' })
      },
    }).addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, zips])
  return null
}

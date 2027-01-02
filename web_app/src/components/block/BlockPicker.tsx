// Find your Census block on a map (#4216): the ZIP code's middle, the blocks drawn around it, and a tap to choose yours.
// For a reader whose device can't or won't say where it is, and who would rather not type an address (#6107).
import { useState } from 'react'
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { GeoJSON, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import type { Layer } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {
  askCensus, BLOCK_ZOOM, blockAt, blockLabel, blockPoint, blocksUrl, readZipCentre, widened, zipCentreUrl,
  type BlockProperties, type BlockShapes, type MapBox,
} from '../../utils/censusBlocks'
import type { DevicePoint } from '../../utils/devicePoint'
import ChartFrame from '../chart/ChartFrame'

const LINE = '#0f766e'
const PICKED = '#d97706'
const LEGEND = [
  { key: 'block', label: 'A Census block', color: LINE, shape: 'box' as const },
  { key: 'picked', label: 'The one you tapped', color: PICKED },
]

type Feature = { properties: BlockProperties }

function Blocks({ picked, onTap }: { picked: string | null; onTap: (block: BlockProperties) => void }) {
  const map = useMap()
  const view = (): MapBox | null => {
    if (map.getZoom() < BLOCK_ZOOM) return null
    const b = map.getBounds()
    return widened({ west: b.getWest(), south: b.getSouth(), east: b.getEast(), north: b.getNorth() })
  }
  const [box, setBox] = useState<MapBox | null>(view)
  const [aiming, setAiming] = useState(false)
  useMapEvents({ moveend: () => setBox(view()) })
  const url = box && blocksUrl(box)
  const { data, isError, isFetching, isPlaceholderData, refetch } = useQuery({
    queryKey: ['census-blocks', url],
    queryFn: ({ signal }) => askCensus<BlockShapes>(url!, signal),
    enabled: url !== null,
    staleTime: Infinity,
    placeholderData: keepPreviousData,
  })
  const note = !box ? 'Zoom in to see the blocks.' : isError ? 'The blocks can’t be drawn right now.' : isFetching && !data ? 'Drawing the blocks…' : null
  const chooseMiddle = () => {
    const middle = map.getCenter()
    const found = data && blockAt(data, middle.lng, middle.lat)
    if (found) onTap(found)
  }
  return (
    <>
      {box && data && (
        <GeoJSON
          // The layer keeps the shapes it was made with: new shapes make a new layer. Until an area's own blocks arrive
          // it holds the last area's, so the two have their own keys.
          key={`${url}-${isPlaceholderData}`}
          data={data as never}
          style={(f) => {
            const on = (f as unknown as Feature | undefined)?.properties.GEOID === picked
            return { color: on ? PICKED : LINE, weight: on ? 4 : 1.5, fillColor: on ? PICKED : LINE, fillOpacity: on ? 0.35 : 0.04 }
          }}
          onEachFeature={(f, layer: Layer) => void layer.on('click', () => onTap((f as unknown as Feature).properties))}
        />
      )}
      {note && (
        // Clear of the zoom buttons on its left.
        <p role="status" className="absolute left-14 right-2 top-2 z-[1000] m-0 rounded-lg bg-white/95 px-3 py-2 text-center text-sm font-semibold text-gray-900 shadow">
          {note}
          {isError && (
            <button type="button" onClick={() => void refetch()} className="ml-2 min-h-[44px] font-bold text-teal-800 underline">
              Try again
            </button>
          )}
        </p>
      )}
      {box && data && (
        <>
          {/* For a keyboard or a screen reader, which cannot tap a shape: the arrow keys move the map, and this takes the
              block in its middle. It shows when it has the focus, with a mark on the middle. */}
          <button
            type="button"
            onClick={chooseMiddle}
            onFocus={() => setAiming(true)}
            onBlur={() => setAiming(false)}
            className="sr-only focus:not-sr-only focus:absolute focus:bottom-6 focus:left-2 focus:z-[1000] focus:min-h-[44px] focus:rounded-lg focus:bg-white focus:px-3 focus:text-sm focus:font-bold focus:text-gray-900 focus:shadow"
          >
            Choose the block in the middle of the map
          </button>
          {aiming && (
            <span aria-hidden="true" className="pointer-events-none absolute left-1/2 top-1/2 z-[1000] -translate-x-1/2 -translate-y-1/2 text-4xl font-black leading-none text-gray-900">
              +
            </span>
          )}
        </>
      )}
    </>
  )
}

export default function BlockPicker({ zip, busy = false, onPick }: { zip: string; busy?: boolean; onPick: (point: DevicePoint) => void }) {
  const [tapped, setTapped] = useState<BlockProperties | null>(null)
  const centre = useQuery({
    queryKey: ['census-zip', zip],
    queryFn: async ({ signal }) => readZipCentre(await askCensus(zipCentreUrl(zip), signal)),
    staleTime: Infinity,
  })
  if (centre.isError) {
    return (
      <p role="alert" className="text-gray-700">
        The Census map can’t be shown right now.{' '}
        <button type="button" onClick={() => void centre.refetch()} className="min-h-[44px] font-bold text-teal-800 underline">
          Try again
        </button>
      </p>
    )
  }
  if (centre.isPending) return <p role="status" className="text-gray-700">Opening the map…</p>
  // A ZIP code used only for post office boxes has no area to draw.
  if (!centre.data) return <p role="status" className="text-gray-700">We can’t draw a map for ZIP code {zip}: the Census Bureau has no area for it.</p>
  return (
    <ChartFrame title={`Tap your block in or near ZIP code ${zip}`} titleAs="h2" legend={LEGEND} source="Block lines: U.S. Census Bureau, 2020, asked by your browser for the area on screen. We don’t store your pick.">
      <div className="relative isolate h-[min(60vh,420px)] w-full overflow-hidden rounded-xl" role="region" aria-label={`Census blocks near ZIP code ${zip}`}>
        <MapContainer key={zip} center={centre.data} zoom={16} minZoom={11} maxZoom={19} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
          <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <Blocks picked={tapped?.GEOID ?? null} onTap={setTapped} />
        </MapContainer>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3" aria-live="polite">
        {tapped ? (
          <>
            <p className="m-0 font-semibold text-gray-900">{blockLabel(tapped.GEOID, tapped.HU100)}</p>
            <button
              type="button"
              disabled={busy}
              onClick={() => onPick(blockPoint(tapped))}
              className="min-h-[44px] rounded-xl bg-[#0f766e] px-6 text-base font-bold text-white hover:bg-[#115e59] disabled:bg-gray-600"
            >
              {busy ? 'Looking…' : 'This is my block'}
            </button>
          </>
        ) : (
          <p className="m-0 text-gray-700">Drag the map to your street, then tap the block your home is in.</p>
        )}
      </div>
    </ChartFrame>
  )
}

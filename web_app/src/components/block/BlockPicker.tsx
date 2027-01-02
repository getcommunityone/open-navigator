// Find your Census block on a map (#4216, #6098), drawn like our other shape maps: the ZIP code as a few named areas, then the
// blocks of the one pressed, each named by its streets. Streets and buildings show only from there. For a reader whose device
// can't or won't say where it is. No street address is asked for.
import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { GeoJSON, MapContainer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import api from '../../lib/api'
import {
  askCensus, blocksUrl, holds, insidePoint, mapName, streetsOf, tapped, tractsUrl, zipUrl,
  type AreaProperties, type BlockProperties, type BlockShapes, type NamedArea, type Shapes, type TappedBlock, type ZipAreas,
} from '../../utils/censusBlocks'
import type { DevicePoint } from '../../utils/devicePoint'
import { prefersLessMotion } from '../../utils/heroZoom'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { StreetTiles } from '../stance/SpotLayer'

const AREA = '#0f766e'
const WIDER = '#64748b'
const PICKED = '#d97706'
const ZIP_EDGE = '#1f2937'

const ZIP_KEY: LegendItem = { key: 'zip', label: 'Edge of the ZIP code', color: ZIP_EDGE, shape: 'line' }
const AREAS_KEY: LegendItem[] = [{ key: 'area', label: 'Part of the ZIP code where people live', color: AREA }, ZIP_KEY]
const BLOCKS_KEY: LegendItem[] = [
  { key: 'named', label: 'A block named by its streets', color: AREA },
  { key: 'wider', label: 'A block that goes by the area’s name', color: WIDER },
  { key: 'picked', label: 'Your pick', color: PICKED },
  ZIP_KEY,
]

const linkStyle = 'inline-flex min-h-[44px] items-center font-bold text-teal-800 underline underline-offset-4'
const propsOf = <P,>(f: unknown) => (f as { properties: P }).properties

/** Moves the map to `to`: smoothly, or at once for a reader who asked for less motion. */
function Camera({ to, maxZoom }: { to: L.LatLngBounds; maxZoom: number }) {
  const map = useMap()
  const placed = useRef(false)
  useEffect(() => {
    if (!to.isValid()) return
    const options = { padding: [14, 14] as [number, number], maxZoom }
    if (!placed.current || prefersLessMotion()) map.fitBounds(to, { ...options, animate: false })
    else map.flyToBounds(to, { ...options, duration: 0.8 })
    placed.current = true
  }, [map, to, maxZoom])
  return null
}

/** The areas' names, written on them. Where they don't all fit, each shape has its number in the list under the map instead. */
function Names({ areas, shapes }: { areas: readonly NamedArea[]; shapes: Shapes }) {
  const map = useMap()
  useEffect(() => {
    const labels = areas.flatMap((a, i) => {
      const shape = shapes.features.find((f) => f.properties.GEOID === a.geoid)
      const at = a.latitude != null && a.longitude != null ? { latitude: a.latitude, longitude: a.longitude } : shape && insidePoint(shape.properties)
      if (!at) return []
      const words = document.createElement('span')
      words.style.cssText = 'display:block;width:max-content;max-width:132px;white-space:normal;text-align:center;font-weight:700;font-size:13px;line-height:1.25;color:#111827'
      const label = L.tooltip({ permanent: true, direction: 'center', opacity: 0.95 }).setLatLng([at.latitude, at.longitude]).setContent(words).addTo(map)
      return [{ label, words, name: mapName(a.name), number: String(i + 1) }]
    })
    const write = (say: (l: (typeof labels)[number]) => string) =>
      labels.map((l) => {
        l.words.textContent = say(l)
        l.label.update()
        return l.label.getElement()!.getBoundingClientRect()
      })
    const fit = () => {
      const boxes = write((l) => l.name)
      const frame = map.getContainer().getBoundingClientRect()
      const clash = boxes.some((x, i) => x.left < frame.left || x.right > frame.right || boxes.slice(0, i).some((y) => x.left < y.right && y.left < x.right && x.top < y.bottom && y.top < x.bottom))
      if (clash) write((l) => l.number)
    }
    fit()
    map.on('zoomend', fit)
    return () => {
      map.off('zoomend', fit)
      labels.forEach(({ label }) => label.remove())
    }
  }, [map, areas, shapes])
  return null
}

/** For a mouse: the name follows the pointer. A finger has the list and the card under the map, and a bubble would cover the block. */
const hover = (layer: L.Layer, name: string) => {
  if (!window.matchMedia?.('(hover: hover)').matches) return
  // The name is our own data, and still goes in as text.
  const words = document.createElement('span')
  words.textContent = name
  words.style.cssText = 'display:block;width:max-content;max-width:220px;white-space:normal;font-weight:600;font-size:13px'
  layer.bindTooltip(words, { sticky: true, direction: 'top' })
  layer.on('mouseover', () => (layer as L.Path).setStyle({ weight: 4 }))
  layer.on('mouseout', () => (layer as L.Path).setStyle({ weight: 1.5 }))
}

function Blocks({ shapes, area, picked, onTap }: { shapes: BlockShapes; area: NamedArea; picked: string | null; onTap: (block: TappedBlock) => void }) {
  const named = useMemo(() => new Map(area.blocks?.map((b) => [b.geoid, b.name])), [area])
  return (
    <GeoJSON
      key={`${area.geoid}-${shapes.features.length}`}
      data={shapes as never}
      style={(f) => {
        const { GEOID } = propsOf<BlockProperties>(f)
        if (GEOID === picked) return { color: PICKED, weight: 4, fillColor: PICKED, fillOpacity: 0.4 }
        const color = named.has(GEOID) ? AREA : WIDER
        return { color, weight: 1.5, fillColor: color, fillOpacity: named.has(GEOID) ? 0.28 : 0.14 }
      }}
      onEachFeature={(f, layer) => {
        const block = propsOf<BlockProperties>(f)
        hover(layer, mapName(named.get(block.GEOID) ?? area.name))
        layer.on('click', () => onTap(tapped(block, area)))
      }}
    />
  )
}

interface ListRow {
  key: string
  /** Its number on the map. */
  number?: number
  words: string
  on?: boolean
  press: () => void
}

/** The same choices as buttons: for a keyboard, a screen reader, or a shape too small to press. */
function NameList({ title, rows }: { title: string; rows: readonly ListRow[] }) {
  if (rows.length === 0) return null
  return (
    <div className="mt-4">
      <h3 className="m-0 text-base font-bold text-gray-900">{title}</h3>
      <ul className="m-0 mt-2 grid max-h-72 list-none gap-2 overflow-y-auto p-0 sm:grid-cols-2">
        {rows.map((r) => (
          <li key={r.key}>
            <button
              type="button"
              onClick={r.press}
              aria-pressed={r.on}
              className={`min-h-[44px] w-full rounded-lg border px-3 py-2 text-left text-[15px] font-semibold ${r.on ? 'border-amber-600 bg-amber-50 text-gray-900' : 'border-gray-300 bg-white text-teal-900 hover:bg-teal-50'}`}
            >
              {r.number && <span className="mr-2 inline-block min-w-[1.5rem] rounded bg-teal-800 px-1.5 text-center text-sm font-bold text-white">{r.number}</span>}
              {r.words}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

const byStreets = new Intl.Collator('en', { numeric: true })

function ZipMap({ zip, areas, outline, tracts, busy, onPick }: { zip: string; areas: readonly NamedArea[]; outline: Shapes; tracts: Shapes; busy: boolean; onPick: (point: DevicePoint) => void }) {
  // A ZIP code of one area opens on its blocks.
  const only = areas.length === 1 ? areas[0]!.geoid : null
  const [open, setOpen] = useState<string | null>(only)
  const [pick, setPick] = useState<TappedBlock | null>(null)
  const back = useRef<HTMLButtonElement>(null)
  const area = areas.find((a) => a.geoid === open) ?? null
  const blocks = useQuery({
    queryKey: ['census-blocks', open],
    queryFn: ({ signal }) => askCensus<BlockShapes>(blocksUrl(open!), signal),
    enabled: open !== null,
    staleTime: Infinity,
  })
  const shapes = area ? blocks.data : undefined
  const choose = (geoid: string | null) => {
    setPick(null)
    setOpen(geoid)
  }
  // The list button just pressed is gone: a keyboard reader goes on from the way back.
  useEffect(() => {
    if (open && !only) back.current?.focus({ preventScroll: true })
  }, [open, only])

  const whole = useMemo(() => L.geoJSON(outline as never).getBounds(), [outline])
  const view = useMemo(() => {
    if (!open) return whole
    const tract = tracts.features.filter((f) => f.properties.GEOID === open)
    // A tract can go on far past the ZIP code: show the part of it where people live in this one.
    const lived = shapes?.features.filter((f) => f.properties.HU100 > 0 && holds(outline, insidePoint(f.properties)))
    return L.geoJSON({ type: 'FeatureCollection', features: lived?.length ? lived : tract } as never).getBounds()
  }, [open, whole, tracts, shapes, outline])
  const [near, setNear] = useState<L.LatLngBounds | null>(null)
  useEffect(() => setNear(null), [open])

  const rows: ListRow[] = !area
    ? areas.map((a, i) => ({ key: a.geoid, number: i + 1, words: mapName(a.name), press: () => choose(a.geoid) }))
    : (shapes ? (area.blocks ?? []) : [])
        .map((b) => ({ b, words: streetsOf(b.name) }))
        .sort((x, y) => byStreets.compare(x.words, y.words))
        .map(({ b, words }) => ({
          key: b.geoid,
          words,
          on: pick?.geoid === b.geoid,
          press: () => {
            const shape = shapes!.features.find((f) => f.properties.GEOID === b.geoid)
            if (!shape) return
            setPick(tapped(shape.properties, area))
            setNear(L.geoJSON(shape as never).getBounds().pad(0.4))
          },
        }))

  return (
    <ChartFrame
      title={area ? `Tap your block in ${mapName(area.name)}` : `Which part of ZIP code ${zip} is home?`}
      titleAs="h2"
      titleClassName="!text-xl"
      legend={area ? BLOCKS_KEY : AREAS_KEY}
      source="Shapes: U.S. Census Bureau, 2020. We don’t store your pick."
      controls={
        area && !only ? (
          <button ref={back} type="button" onClick={() => choose(null)} className={linkStyle}>
            ← All of ZIP code {zip}
          </button>
        ) : undefined
      }
    >
      <div className="relative isolate h-[min(64vh,480px)] w-full overflow-hidden rounded-xl" role="region" aria-label={area ? `Census blocks in ${mapName(area.name)}` : `Areas of ZIP code ${zip}`}>
        <MapContainer bounds={whole} minZoom={8} maxZoom={19} zoomSnap={0.25} scrollWheelZoom={false} style={{ height: '100%', width: '100%', background: '#f1f5f4' }}>
          <Camera to={near ?? view} maxZoom={17} />
          {/* Streets and buildings belong to the closest level, as on our other maps (#5638). */}
          {area && <StreetTiles />}
          <GeoJSON
            key={`areas-${open}`}
            data={tracts as never}
            filter={(f) => propsOf<AreaProperties>(f).GEOID !== open}
            // Around an open part, its neighbours fade back.
            style={() => (area ? { color: WIDER, weight: 1.5, fillColor: '#ffffff', fillOpacity: 0.65 } : { color: '#ffffff', weight: 1.5, fillColor: AREA, fillOpacity: 0.62 })}
            onEachFeature={(f, layer) => {
              const { GEOID } = propsOf<AreaProperties>(f)
              hover(layer, mapName(areas.find((a) => a.geoid === GEOID)?.name ?? ''))
              layer.on('click', () => choose(GEOID))
            }}
          />
          {!area && <Names areas={areas} shapes={tracts} />}
          {area && shapes && <Blocks shapes={shapes} area={area} picked={pick?.geoid ?? null} onTap={setPick} />}
          <GeoJSON key={`zip-${open}`} data={outline as never} interactive={false} style={{ color: ZIP_EDGE, weight: 2, dashArray: '6 5', fill: false }} />
        </MapContainer>
        {area && !shapes && (
          <p role="status" className="absolute left-14 right-2 top-2 z-[1000] m-0 rounded-lg bg-white/95 px-3 py-2 text-center text-sm font-semibold text-gray-900 shadow">
            {blocks.isError ? 'The blocks can’t be drawn right now.' : 'Drawing the blocks…'}
            {blocks.isError && (
              <button type="button" onClick={() => void blocks.refetch()} className="ml-2 min-h-[44px] font-bold text-teal-800 underline">
                Try again
              </button>
            )}
          </p>
        )}
      </div>
      <div className="mt-3" aria-live="polite">
        {pick ? (
          <PickedBlock pick={pick} busy={busy} onPick={onPick} />
        ) : (
          <p className="m-0 text-gray-700">{area ? 'Tap the block your home is in, or choose it by its streets below.' : 'Press the part you live in to see its blocks.'}</p>
        )}
      </div>
      <NameList key={open} title={area ? 'Blocks by their streets' : `Parts of ZIP code ${zip}`} rows={rows} />
    </ChartFrame>
  )
}

export function PickedBlock({ pick, busy, onPick }: { pick: TappedBlock; busy: boolean; onPick: (point: DevicePoint) => void }) {
  return (
    <div className="rounded-xl border-2 border-amber-600 bg-amber-50 p-4">
      <p className="m-0 font-semibold text-gray-900">You picked {pick.why ? `a block in ${pick.name}` : pick.name}.</p>
      {pick.why && <p className="m-0 mt-1 text-sm text-gray-700">{pick.why}</p>}
      <button
        type="button"
        disabled={busy}
        onClick={() => onPick(pick.point)}
        className="mt-3 min-h-[44px] rounded-xl bg-[#0f766e] px-6 text-base font-bold text-white hover:bg-[#115e59] disabled:bg-gray-600"
      >
        {busy ? 'Looking…' : 'This is my block'}
      </button>
    </div>
  )
}

export default function BlockPicker({ zip, busy = false, onPick }: { zip: string; busy?: boolean; onPick: (point: DevicePoint) => void }) {
  const names = useQuery({
    queryKey: ['zip-areas', zip],
    // In the body, so the ZIP code is in no address or log of ours.
    queryFn: async ({ signal }) => (await api.post<ZipAreas>('/near-home/areas', { zip }, { signal })).data,
    staleTime: Infinity,
  })
  const outline = useQuery({ queryKey: ['census-zip', zip], queryFn: ({ signal }) => askCensus<Shapes>(zipUrl(zip), signal), staleTime: Infinity })
  const areas = names.data?.areas
  const tracts = useQuery({
    queryKey: ['census-tracts', zip],
    queryFn: ({ signal }) => askCensus<Shapes>(tractsUrl(areas!.map((a) => a.geoid)), signal),
    enabled: Boolean(areas?.length),
    staleTime: Infinity,
  })
  const parts = [names, outline, tracts]
  if (parts.some((q) => q.isError)) {
    return (
      <p role="alert" className="text-gray-700">
        The block map can’t be shown right now.{' '}
        <button type="button" onClick={() => parts.forEach((q) => q.isError && void q.refetch())} className={linkStyle}>
          Try again
        </button>
      </p>
    )
  }
  // A ZIP code used only for post office boxes has no area to draw.
  if (names.data && !areas?.length) return <p role="status" className="text-gray-700">We can’t draw a map for ZIP code {zip}: the Census Bureau counts no homes there.</p>
  if (!areas || !outline.data || !tracts.data) return <p role="status" className="text-gray-700">Opening the map…</p>
  return <ZipMap zip={zip} areas={areas} outline={outline.data} tracts={tracts.data} busy={busy} onPick={onPick} />
}

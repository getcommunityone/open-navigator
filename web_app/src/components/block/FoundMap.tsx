// The street map under "Your block" (#6107): the whole block outlined, or the blocks that meet at a corner with their numbers.
import { useEffect, useMemo } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { CircleMarker, MapContainer, Marker, Polygon, useMap } from 'react-leaflet'
import type { FoundView, LatLon } from '../../utils/cornerPicture'
import { StreetTiles } from '../stance/SpotLayer'
import type { Home } from '../../utils/savedHome'
import { BLOCK, CORNER, PICKED } from './foundColors'
import { homeIcon } from './homePin'

const EVERYWHERE: LatLon[] = [[-85, -180], [-85, 180], [85, 180], [85, -180]]

/** Opens on the whole box, and again when the map's own size changes (a phone turned on its side). */
function Fit({ box }: { box: FoundView['box'] }) {
  const map = useMap()
  useEffect(() => {
    const fit = () => void map.fitBounds(box, { padding: [18, 18], maxZoom: 18, animate: false })
    fit()
    map.on('resize', fit)
    return () => void map.off('resize', fit)
  }, [map, box])
  return null
}

const numberIcon = (n: number) =>
  L.divIcon({
    className: '',
    iconSize: [32, 32],
    html: `<span style="display:flex;width:32px;height:32px;align-items:center;justify-content:center;border-radius:9999px;border:2px solid #fff;background:#111827;color:#fff;font-size:16px;font-weight:700">${n}</span>`,
  })

export default function FoundMap({ view, home, picked, busy, label, onPick }: { view: FoundView; home: Home | null; picked: string | null; busy: boolean; label: string; onPick: (geoid: string) => void }) {
  const corner = view.corner
  const pick = (geoid: string) => ({ click: () => void (corner && !busy && onPick(geoid)) })
  const house = useMemo(homeIcon, [])
  const icons = useMemo(() => view.blocks.map((_, i) => numberIcon(i + 1)), [view])
  return (
    <div className="isolate mt-2 h-[min(60vh,440px)] w-full overflow-hidden rounded-xl" role="region" aria-label={label} data-found-map="">
      <MapContainer bounds={view.box} maxZoom={19} zoomSnap={0.25} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
        <Fit box={view.box} />
        <StreetTiles />
        {/* Around the reader's own block the map fades back, so the streets in and beside it read first. */}
        {!corner && <Polygon positions={[EVERYWHERE, ...view.blocks.flatMap((b) => b.rings)]} interactive={false} pathOptions={{ stroke: false, fillColor: '#ffffff', fillOpacity: 0.5 }} />}
        {view.blocks.map((b) => {
          const on = !corner || picked === b.geoid
          return (
            <Polygon
              key={b.geoid}
              positions={b.rings.map((r) => [r])}
              interactive={Boolean(corner)}
              eventHandlers={pick(b.geoid)}
              pathOptions={{ color: on ? PICKED : BLOCK, weight: on ? 4 : 2.5, fillColor: on ? PICKED : BLOCK, fillOpacity: !corner ? 0.08 : on ? 0.3 : 0.12 }}
            />
          )
        })}
        {corner && <CircleMarker center={corner} radius={7} interactive={false} pathOptions={{ color: '#fff', weight: 2, fillColor: CORNER, fillOpacity: 1 }} />}
        {/* The same blocks are buttons under the map, for a keyboard. */}
        {corner && view.blocks.map((b, i) => <Marker key={b.geoid} position={b.at} icon={icons[i]!} keyboard={false} eventHandlers={pick(b.geoid)} />)}
        {home && <Marker position={[home.lat, home.lon]} icon={house} title="Your home" alt="Your home" keyboard={false} interactive={false} />}
      </MapContainer>
    </div>
  )
}

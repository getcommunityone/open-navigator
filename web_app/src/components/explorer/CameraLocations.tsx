import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { MinusIcon, PlusIcon, VideoCameraIcon } from '@heroicons/react/24/outline'
import { fetchAlprCameraCounties, fetchAlprCameraStates } from '../../api/alprCameras'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO } from '../../lib/dotMatrix'
import CensusDrilldownStage, { type StageHoverInfo } from '../CensusDrilldownStage'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { useMapDrill } from '../../hooks/useMapDrill'
import { colorFromT } from '../../utils/censusMapTransforms'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'

/** The metric panel's "Flock and license plate readers" group (#5286): where cameras are, not what meetings said. */
export function CameraGroup({ active, onPick }: { active: boolean; onPick: () => void }) {
  const [toggled, setToggled] = useState<boolean | null>(null)
  const open = toggled ?? active
  const Sign = open ? MinusIcon : PlusIcon
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setToggled(!open)}
        className="flex w-full items-center gap-2.5 px-3 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50"
      >
        <VideoCameraIcon className="h-[18px] w-[18px] shrink-0 text-slate-500" aria-hidden />
        <span className="min-w-0 flex-1">Flock and license plate readers</span>
        <Sign className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
      </button>
      {open ? (
        <div className="border-t border-slate-200 p-1.5">
          <button
            type="button"
            aria-current={active ? 'true' : undefined}
            onClick={onPick}
            className={`block w-full rounded-md px-2 py-2 text-left text-sm ${active ? 'bg-indigo-100 font-medium text-indigo-900' : 'text-slate-600 hover:bg-slate-100'}`}
          >
            Camera locations
          </button>
        </div>
      ) : null}
    </div>
  )
}

const fetchTopo = async (url: string) => (await fetch(url)).json()
const noop = () => {}
const NONE = { min: 0, max: 1 }
const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const count = (n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? 'camera' : 'cameras'}`

/** A gradient map of the license plate reader cameras mapped in each state, or each county of one state. */
export function CameraMapView() {
  const drill = useMapDrill()
  const mapState = drill.state
  const [hover, setHover] = useState<StageHoverInfo | null>(null)
  const states = useQuery({ queryKey: ['explorer-cameras', 'states'], queryFn: fetchAlprCameraStates, staleTime: 30 * 60_000, retry: 1 })
  const counties = useQuery({
    queryKey: ['explorer-cameras', 'counties', mapState],
    queryFn: () => fetchAlprCameraCounties(mapState!),
    enabled: Boolean(mapState),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  const statesTopo = useQuery({ queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: Infinity })
  const countiesTopo = useQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: Infinity, enabled: Boolean(mapState) })

  const rows: { id: string; name: string; n: number }[] = mapState
    ? (counties.data?.counties ?? []).map((c) => ({ id: c.county_geoid, name: c.county_name ?? c.county_geoid, n: c.cameras }))
    : (states.data?.states ?? []).flatMap((s) => (CODE_TO_FIPS[s.state_code] ? [{ id: CODE_TO_FIPS[s.state_code]!, name: s.state ?? s.state_code, n: s.cameras }] : []))
  const display = Object.fromEntries(rows.map((r) => [r.id, r.n]))
  const top = [...rows].sort((a, b) => b.n - a.n)[0]
  const min = rows.length ? Math.min(...rows.map((r) => r.n)) : 0
  const range = { min: 0, max: top?.n || 1 }
  const place = mapState ? STATE_CODE_TO_NAME[mapState] ?? mapState : 'the United States'
  const title = top ? `${top.name} has the most mapped license plate reader cameras: ${top.n.toLocaleString('en-US')}` : `License plate reader cameras in ${place}`
  const legend: LegendItem[] = [
    {
      key: 'ramp',
      label: top ? `${count(min)} to ${count(top.n)} mapped` : 'Cameras mapped',
      color: colorFromT(0.5),
      shape: 'ramp',
      ramp: [0, 0.25, 0.5, 0.75, 1].map((t) => colorFromT(t)),
    },
    { key: 'none', label: 'None mapped', color: colorFromT(null) },
  ]
  const failed = states.isError || counties.isError || statesTopo.isError

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <h2 className="text-lg font-semibold text-slate-900">Flock and license plate readers: camera locations</h2>
      <div className="rounded-lg border border-slate-200 bg-white p-2 shadow-sm">
        {mapState ? (
          <button type="button" className="mb-1 text-sm font-medium text-blue-700 underline" onClick={() => drill.open(null)}>
            Back to the United States
          </button>
        ) : null}
        {failed ? (
          <p className="p-4 text-sm text-slate-600">The map could not be loaded right now.</p>
        ) : (
          <ChartFrame title={title} caption={`Cameras mapped, by ${mapState ? 'county' : 'state'}. A count of what volunteers have mapped, so the real number is likely higher.`} legend={legend}>
            <CensusDrilldownStage
              view={mapState ? 'state' : 'nation'}
              statesTopo={statesTopo.data ?? null}
              countiesTopo={countiesTopo.data ?? null}
              selectedStateFips={mapState ? CODE_TO_FIPS[mapState] ?? null : null}
              selectedCountyGeoid={null}
              stateDisplayById={mapState ? {} : display}
              countyDisplayByGeoid={mapState ? display : {}}
              stateChoroExtent={range}
              countyChoroExtent={range}
              stateBubbleExtent={NONE}
              countyBubbleExtent={NONE}
              scale="sqrt"
              viz="filled"
              onPickState={(fips) => {
                setHover(null)
                drill.open(STATE_FIPS_TO_CODE[fips] ?? null)
              }}
              onPickCounty={noop}
              onResetToNation={() => drill.open(null)}
              onHoverInfo={setHover}
            />
          </ChartFrame>
        )}
        {hover ? (
          <p className="mt-1 text-sm text-slate-800" aria-live="polite">
            <strong>{hover.name}:</strong> {hover.value != null ? `${count(hover.value)} mapped` : 'none mapped'}
          </p>
        ) : null}
        <p className="mt-1 text-xs text-slate-600">
          Camera locations:{' '}
          <a className="underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
            © OpenStreetMap contributors
          </a>{' '}
          and DeFlock (ODbL).
        </p>
      </div>
    </div>
  )
}

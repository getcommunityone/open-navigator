import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchAlprCameraCounties, fetchAlprCameraStates } from '../../api/alprCameras'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO } from '../../lib/dotMatrix'
import CensusDrilldownStage, { type StageHoverInfo } from '../CensusDrilldownStage'
import ChartFrame from '../chart/ChartFrame'
import { ChoroplethLegend } from '../CensusMapLegends'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useMapDrill } from '../../hooks/useMapDrill'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'
import ExplorerMapLayout, { RegionDetails } from './ExplorerMapLayout'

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
  const phone = useMediaQuery('(max-width: 640px)')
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
  const range = { min: 0, max: top?.n || 1 }
  const place = mapState ? STATE_CODE_TO_NAME[mapState] ?? mapState : 'the United States'
  const title = top ? `${top.name} has the most mapped license plate reader cameras: ${top.n.toLocaleString('en-US')}` : `License plate reader cameras in ${place}`
  const legend = (
    <ChoroplethLegend
      min={range.min}
      max={range.max}
      scale="sqrt"
      format={(v) => Math.round(v).toLocaleString('en-US')}
      among={mapState ? 'counties' : 'states'}
      values={phone ? 3 : 5}
      figures={rows.map((r) => r.n)}
      direction="Darker is more cameras mapped."
      unit="mapped"
      none="None mapped"
      metricHelp="A count of what volunteers have mapped, so the real number is likely higher. The colors spread out the low counts, so places with a few cameras can be told apart."
    />
  )
  const failed = states.isError || counties.isError || statesTopo.isError

  const loading = statesTopo.isPending || (mapState ? counties.isPending : states.isPending)
  const level = mapState ? 'state' : 'nation'
  const map = (bar: ReactNode) => failed ? (
    <LoadError what="the map" />
  ) : loading ? (
    <p className="p-4 text-sm">
      <InlineSkeleton width="30ch" />
    </p>
  ) : (
    <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} caption={`Flock and license plate readers: cameras mapped, by ${mapState ? 'county' : 'state'}`} legend={legend}>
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
        onHoverInfo={(info) => !(mapState && info?.kind === 'state') && setHover(info)}
      />
      <div className="mt-2">{bar}</div>
    </ChartFrame>
  )

  return (
    <ExplorerMapLayout
      map={map}
      state={mapState}
      onState={(code) => {
        setHover(null)
        drill.open(code)
      }}
      status={mapState ? (loading ? place : `${place}: ${rows.length} counties with mapped cameras.`) : 'Pick any state to open it.'}
      aside={
        <>
          <RegionDetails name={hover?.name ?? null} level={level} showing="mapped license plate reader cameras">
            {hover ? (
              <p className="mt-1 text-sm text-slate-800" aria-live="polite">
                {hover.value != null ? `${count(hover.value)} mapped` : 'None mapped'}
              </p>
            ) : null}
          </RegionDetails>
          <p className="text-[11px] leading-snug text-slate-600">
            A count of what volunteers have mapped, so the real number is likely higher. Camera locations:{' '}
            <a className="underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
              © OpenStreetMap contributors
            </a>{' '}
            and DeFlock (ODbL).
          </p>
        </>
      }
    />
  )
}

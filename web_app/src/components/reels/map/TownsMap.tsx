// The states whose towns have clips (#5525), on the national map. The towns are in the list under it.
import { useMemo } from 'react'
import { geoPath } from 'd3-geo'
import { feature } from 'topojson-client'
import { useQuery } from '@tanstack/react-query'
import ChartFrame from '../../chart/ChartFrame'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { fetchTopo, STATES_ALBERS_TOPO } from '../../../lib/dotMatrix'
import type { TownCount } from '../../../api/reelMap'
import { DARK_FRAME, STATE_NONE, STATE_WITH_CLIPS } from './mapColors'

// eslint-disable-next-line react-refresh/only-export-components
export function townsTitle(towns: readonly Pick<TownCount, 'state'>[]): string {
  const states = new Set(towns.flatMap((t) => t.state ?? [])).size
  return `Clips from ${towns.length} ${towns.length === 1 ? 'place' : 'places'} in ${states} ${states === 1 ? 'state' : 'states'}`
}

interface Shape {
  id?: string | number
  properties?: { name?: string }
}

export default function TownsMap({ towns }: { towns: readonly TownCount[] }) {
  const { data: topo, isError } = useQuery({
    queryKey: ['us-atlas-states-albers'],
    queryFn: () => fetchTopo(STATES_ALBERS_TOPO),
    staleTime: 60 * 60_000,
  })
  const shapes = useMemo(() => {
    if (!topo) return null
    const path = geoPath()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const { features } = feature(topo as any, (topo as any).objects.states) as unknown as { features: Shape[] }
    return features.map((f) => ({ id: String(f.id), name: f.properties?.name ?? '', d: path(f as never) ?? '' }))
  }, [topo])
  const states = new Set(towns.flatMap((t) => t.state ?? []))
  return (
    <ChartFrame
      title={townsTitle(towns)}
      titleAs="h3"
      legend={[
        { key: 'some', label: 'Has clips', color: STATE_WITH_CLIPS },
        { key: 'none', label: 'None yet', color: STATE_NONE, outline: '#78716c' },
      ]}
      {...DARK_FRAME}
    >
      {isError ? (
        <p className="py-6 text-[15px] text-stone-200">The map could not be loaded. The places are listed below.</p>
      ) : !shapes ? (
        <PanelSkeleton what="the map" minHeight={200} />
      ) : (
        <svg viewBox="0 0 975 610" className="my-2 block w-full" role="img" aria-label={`Map of the United States. States with clips: ${[...states].sort().join(', ')}.`}>
          {shapes.map((s) => <path key={s.id} d={s.d} fill={states.has(s.name) ? STATE_WITH_CLIPS : STATE_NONE} stroke="#0f1716" strokeWidth={1.5} />)}
        </svg>
      )}
    </ChartFrame>
  )
}

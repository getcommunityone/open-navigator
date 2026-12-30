// The states whose towns have clips (#5525), on the national map. The towns are in the list under it, and pressing a state
// narrows that list to it (#5589). A small state is hard to press on a phone, so the list has the same choice in a menu.
import { useMemo, useState } from 'react'
import { geoPath } from 'd3-geo'
import { feature } from 'topojson-client'
import { useQuery } from '@tanstack/react-query'
import ChartFrame from '../../chart/ChartFrame'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { fetchTopo, STATES_ALBERS_TOPO } from '../../../lib/dotMatrix'
import type { TownCount } from '../../../api/reelMap'
import { moments, type StateClips } from '../../../utils/reelMap'
import { DARK_FRAME, DARK_LOADING, STATE_NONE, STATE_PICKED, STATE_WITH_CLIPS } from './mapColors'

// eslint-disable-next-line react-refresh/only-export-components
export function townsTitle(towns: readonly Pick<TownCount, 'state'>[], about = ''): string {
  const states = new Set(towns.flatMap((t) => t.state ?? [])).size
  const clips = about ? `${about.charAt(0).toUpperCase()}${about.slice(1)}: clips` : 'Clips'
  return `${clips} from ${towns.length} ${towns.length === 1 ? 'place' : 'places'} in ${states} ${states === 1 ? 'state' : 'states'}`
}

interface Shape {
  id?: string | number
  properties?: { name?: string }
}

export default function TownsMap({ towns, states, picked, onPick, about = '' }: {
  towns: readonly TownCount[]
  /** The topic and dates the towns are narrowed to, for the title. Empty for every clip. */
  about?: string
  /** The states with clips. The others can't be pressed. */
  states: readonly StateClips[]
  /** The code of the state the list is narrowed to. */
  picked: string | null
  /** A second press on the same state gives null: every state again. */
  onPick: (state: string | null) => void
}) {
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
  const byName = new Map(states.map((s) => [s.name, s]))
  // The state the keyboard is on. Its ring is drawn after the states, so a neighbour never covers part of it.
  const [focused, setFocused] = useState<string | null>(null)
  const ring = shapes?.find((s) => s.name === focused)
  return (
    <ChartFrame
      title={townsTitle(towns, about)}
      titleAs="h3"
      legend={[
        { key: 'some', label: 'Has clips', color: STATE_WITH_CLIPS },
        { key: 'none', label: about ? 'None' : 'None yet', color: STATE_NONE, outline: '#78716c' },
        ...(picked ? [{ key: 'on', label: 'The state listed below', color: STATE_PICKED }] : []),
      ]}
      {...DARK_FRAME}
    >
      {isError ? (
        <p className="py-6 text-[15px] text-stone-200">The map could not be loaded. The places are listed below.</p>
      ) : !shapes ? (
        <PanelSkeleton className={DARK_LOADING} what="the map" minHeight={200} />
      ) : (
        <svg viewBox="0 0 975 610" className="my-2 block w-full" role="group" aria-label="Map of the United States. Press a state with clips to see its places.">
          {shapes.map((s) => {
            const state = byName.get(s.name)
            if (!state) return <path key={s.id} d={s.d} fill={STATE_NONE} stroke="#0f1716" strokeWidth={1.5} aria-hidden="true" />
            const on = state.code === picked
            const press = () => onPick(on ? null : state.code)
            return (
              <path
                key={s.id}
                d={s.d}
                role="button"
                tabIndex={0}
                aria-pressed={on}
                aria-label={`${state.name}, ${moments(state.count)}`}
                data-testid="map-state"
                onClick={press}
                onFocus={(e) => setFocused(e.currentTarget.matches(':focus-visible') ? s.name : null)}
                onBlur={() => setFocused(null)}
                onKeyDown={(e) => {
                  if (e.key !== 'Enter' && e.key !== ' ') return
                  e.preventDefault()
                  press()
                }}
                fill={on ? STATE_PICKED : STATE_WITH_CLIPS}
                strokeWidth={1.5}
                className="cursor-pointer stroke-[#0f1716] !outline-none hover:stroke-white"
              />
            )
          })}
          {ring && <path d={ring.d} fill="none" stroke="#fff" strokeWidth={5} strokeLinejoin="round" pointerEvents="none" aria-hidden="true" />}
        </svg>
      )}
    </ChartFrame>
  )
}

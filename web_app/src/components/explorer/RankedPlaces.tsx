import { useState } from 'react'
import ChartFrame from '../chart/ChartFrame'
import { colorFromT } from '../../utils/censusMapTransforms'
import type { RankedPlace } from '../../utils/rankedPlaces'

/** Rows shown before the reader asks for the rest. */
export const SHOWN_AT_FIRST = 8

const BAR = colorFromT(0.7)

interface Props {
  /** Says what is listed and which way it runs: "States, highest first". */
  title: string
  /** What a longer bar means, for the key. */
  barLabel: string
  places: readonly RankedPlace[]
  format: (v: number) => string
  onPick: (id: string) => void
  /** False for a place that has a figure and no map of its own: its row is plain words. */
  canOpen?: (id: string) => boolean
  /** The place that is open, marked in the list. */
  current?: string | null
  /** The word on the button that shows the rest: "states", "counties". */
  noun: string
  source?: string
}

/** The places on the map, in order, beside it (#5538). Pressing one opens it, as pressing it on the map does. */
export default function RankedPlaces({ title, barLabel, places, format, onPick, canOpen, current = null, noun, source }: Props) {
  const [all, setAll] = useState(false)
  if (!places.length) return null
  const top = Math.max(...places.map((p) => p.value))
  // A bar's length compares sizes, so it is drawn only when every figure is a size: a change can be below zero.
  const bars = top > 0 && places.every((p) => p.value >= 0)
  const rows = all ? places : places.slice(0, SHOWN_AT_FIRST)
  return (
    <ChartFrame
      titleAs="h2"
      title={title}
      titleClassName="!font-sans !text-[15px]"
      className="rounded-xl border border-slate-200 bg-white p-4"
      legend={bars ? [{ key: 'bar', label: barLabel, color: BAR }] : <span>{barLabel}</span>}
      source={source}
      rootProps={{ 'data-testid': 'ranked-places' }}
    >
      <ol className="m-0 list-none divide-y divide-slate-200 border-y border-slate-200 p-0">
        {rows.map((p) => {
          const row = `grid min-h-11 w-full items-center gap-2 py-1 text-left text-[15px] text-slate-900 ${bars ? 'grid-cols-[minmax(0,1fr)_4rem_5rem]' : 'grid-cols-[minmax(0,1fr)_auto]'}`
          const cells = (
            <>
              <span className="min-w-0 font-semibold leading-tight">{p.name}</span>
              {bars ? <span className="h-2 rounded-full" style={{ background: BAR, width: `${Math.max(2, (p.value / top) * 100)}%` }} aria-hidden /> : null}
              <span className="whitespace-nowrap text-right tabular-nums">{format(p.value)}</span>
            </>
          )
          return (
            <li key={p.id}>
              {canOpen && !canOpen(p.id) ? (
                <div className={row}>{cells}</div>
              ) : (
                <button
                  type="button"
                  onClick={() => onPick(p.id)}
                  aria-current={p.id === current ? 'true' : undefined}
                  className={`${row} hover:bg-teal-50 ${p.id === current ? 'bg-teal-50' : ''}`}
                >
                  {cells}
                </button>
              )}
            </li>
          )
        })}
      </ol>
      {places.length > SHOWN_AT_FIRST ? (
        <button type="button" onClick={() => setAll((v) => !v)} aria-expanded={all} className="mt-1 min-h-11 text-[15px] font-semibold text-teal-800 hover:underline">
          {all ? 'Show fewer' : `Show all ${places.length} ${noun}`}
        </button>
      ) : null}
    </ChartFrame>
  )
}

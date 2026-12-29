import { useId, useState } from 'react'
import {
  CENSUS_SCALES,
  bubbleFillFromT,
  bubbleRadiusPx,
  colorFromT,
  metricToDisplayT,
  type CensusScaleId,
} from '../utils/censusMapTransforms'
import type { CensusValueMode } from '../utils/censusMapValueMode'
import type { CensusChoroLegendSemantics } from '../utils/censusDataDictionary'

const CHORO_LEGEND_GRADIENT_STOPS = 17

/** The key's small button and the words it opens, under either kind of key. */
function HowToRead({ paragraphs }: { paragraphs: readonly string[] }) {
  const id = useId()
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        type="button"
        className="min-h-11 text-[14px] font-semibold text-teal-800 hover:underline"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? 'Hide how to read this map' : 'How to read this map'}
      </button>
      <div id={id} hidden={!open} role="region" aria-label="How to read this map" className={open ? 'w-full space-y-2 rounded-lg bg-stone-100 p-3 text-[13px] leading-snug text-slate-800' : ''}>
        {open ? paragraphs.filter(Boolean).map((p) => <p key={p.slice(0, 40)} className="m-0 whitespace-pre-wrap">{p}</p>) : null}
      </div>
    </>
  )
}

/** The filled map's key (#5538): one teal scale with its values, which way it runs, and the colour for no figure. It is
 *  handed to the map's ChartFrame, so a map has one key and not two. */
export function ChoroplethLegend({
  min,
  max,
  scale,
  format,
  valueMode = 'raw',
  metricHelp,
  semantics,
  among,
  values,
  clipped = true,
  direction,
  none = 'No figure',
}: {
  min: number
  max: number
  scale: CensusScaleId
  format: (v: number) => string
  valueMode?: CensusValueMode
  metricHelp?: string
  semantics?: CensusChoroLegendSemantics | null
  /** The areas the colours compare: "states", "counties in Alabama". */
  among: string
  /** How many values stand under the scale: 5 on a computer, 3 on a phone. */
  values: 3 | 5
  /** The scale stops inside the highest and lowest figures, so its ends say "or less" and "or more". */
  clipped?: boolean
  /** What darker means, when it isn't one of the three kinds of Census number. */
  direction?: string
  /** What an area with no colour means. */
  none?: string
}) {
  const n = CHORO_LEGEND_GRADIENT_STOPS
  const stops = Array.from({ length: n }, (_, i) => {
    const u = i / (n - 1)
    return `${colorFromT(metricToDisplayT(min + u * (max - min), min, max, scale) ?? 0)} ${u * 100}%`
  })
  const ticks = Array.from({ length: values }, (_, i) => i / (values - 1))
  const says =
    direction ??
    (valueMode === 'yoy' ? `Darker is a larger increase, among ${among}.` : valueMode === 'vs_natl' ? `Darker is further above the U.S. figure, among ${among}.` : `Darker is higher, among ${among}.`)
  return (
    <div data-testid="census-legend">
      <div className="h-3.5 w-full rounded" style={{ background: `linear-gradient(to right, ${stops.join(', ')})` }} role="img" aria-label="Color scale from low to high" />
      <div className="mt-1 flex justify-between gap-2 text-[13px] tabular-nums text-slate-700">
        {ticks.map((u) => (
          <span key={u}>
            {format(min + u * (max - min))}
            {/* The colours stop near the ends of the figures, so one very high or low place doesn't pale the rest. */}
            {clipped && u === 0 ? ' or less' : clipped && u === 1 ? ' or more' : ''}
          </span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 text-[13px] text-slate-700">
        <span>{says}</span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="inline-block h-3 w-3 rounded-sm border border-slate-400" style={{ background: colorFromT(null) }} />
          {none}
        </span>
        <HowToRead
          paragraphs={[
            semantics?.gradientHint ?? '',
            metricHelp ?? '',
            clipped
              ? `The colors stop just inside the highest and lowest figures, so one very high or low place doesn't make the rest look alike. Color spread: ${CENSUS_SCALES.find((x) => x.id === scale)?.label ?? scale}.`
              : '',
          ]}
        />
      </div>
    </div>
  )
}

/** The bubble map's key: three circles with their values. */
export function BubbleLegend({ min, max, scale, format, metricHelp }: { min: number; max: number; scale: CensusScaleId; format: (v: number) => string; metricHelp?: string }) {
  const items = [0.15, 0.5, 0.88].map((u) => {
    const v = min + u * (max - min)
    return { v, r: bubbleRadiusPx(v, min, max, scale, 4, 22), t: metricToDisplayT(v, min, max, scale) }
  })
  return (
    <div data-testid="census-legend">
      <div className="flex items-end justify-around gap-2 px-2">
        {items.map((it) => (
          <div key={it.v} className="flex flex-col items-center gap-1">
            <div className="rounded-full border border-white shadow" style={{ width: it.r * 2, height: it.r * 2, backgroundColor: bubbleFillFromT(it.t, 0.9) }} />
            <span className="text-[13px] tabular-nums text-slate-700">{format(it.v)}</span>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 text-[13px] text-slate-700">
        <span>A bigger, greener circle is a higher figure.</span>
        <HowToRead paragraphs={[metricHelp ?? '']} />
      </div>
    </div>
  )
}

import { useState } from 'react'
import { RANK_INK } from './storyColors'
import type { RankStripData } from './shapeMeasure'

const BAR_GREY = '#cbd5e1'

/**
 * #2611: the callout's rank strip, one bar per ranked state (or county), most on the left. The highlighted bar is labelled
 * with its name and rank, the ends say "most" and "fewest", and an "i" opens one plain sentence on what the bars are.
 */
export default function RankStrip({ strip, open: openProp = false }: { strip: RankStripData; open?: boolean }) {
  const [open, setOpen] = useState(openProp)
  const n = strip.bars.length
  const one = strip.among === 'counties' ? 'county' : 'state'
  // The label sits over its bar, pulled in at the ends so it never runs past the strip.
  const pos = strip.at >= 0 ? ((strip.at + 0.5) / n) * 100 : null
  return (
    <div className="mt-1 text-[0.68rem] leading-tight text-stone-600" data-rank-strip="">
      {strip.label && pos != null && (
        <div className="relative h-3.5">
          <span className="absolute whitespace-nowrap font-semibold text-stone-800" style={{ left: `${pos}%`, transform: `translateX(-${pos}%)` }} data-rank-label="">
            {strip.label}
          </span>
        </div>
      )}
      <svg viewBox={`0 0 ${n * 4} 20`} className="block h-5 w-full" preserveAspectRatio="none" aria-hidden="true" data-callout-strip="">
        {strip.bars.map((b, k) => (
          <rect key={k} x={k * 4 + 0.5} width={3} y={20 - Math.max(1.5, b * 20)} height={Math.max(1.5, b * 20)} fill={k === strip.at ? RANK_INK : BAR_GREY} />
        ))}
      </svg>
      <div className="flex items-center justify-between gap-2">
        <span>most</span>
        <button
          type="button"
          className="inline-flex h-4 w-4 items-center justify-center rounded-full border border-stone-400 font-serif text-[0.62rem] italic leading-none text-stone-600 hover:border-stone-700 hover:text-stone-800"
          aria-label="How this is ranked"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          i
        </button>
        <span>fewest</span>
      </div>
      {open && (
        <p className="mt-1 text-xs text-stone-600" data-rank-note="">
          Each bar is a {one}; its height is the number of meetings where the public took a side on the question shown. {n.toLocaleString('en-US')} {n === 1 ? `${one} has` : `${strip.among} have`} one.
        </p>
      )}
    </div>
  )
}

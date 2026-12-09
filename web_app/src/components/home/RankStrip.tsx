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
  return (
    <div className="mt-1 text-[0.8rem] leading-tight text-stone-700" data-rank-strip="">
      {/* #2712 (owner): no label over the highlighted bar; the card's rank line ("#14 of 30 states") already says it. */}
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

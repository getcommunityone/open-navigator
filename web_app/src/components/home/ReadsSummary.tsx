import { useLayoutEffect, useRef } from 'react'
import HowCalculated from '../stance/HowCalculated'
import type { SpokeSide } from './questionReads'

/**
 * #3077: the plain-words line over a topic map that says what the checked meeting reads show for the place (or the county
 * under the pointer), with the ⓘ that says what was read, what a side is, the source and what isn't read yet (#2597, #2708).
 *
 * #3275 (owner: "text resizing ... causing the mouse to gyrate on mouse over"): the line sits over the map, so a change in
 * its height moves the map under a still pointer, onto a neighbouring place whose line has the other length, and back. It
 * reserves two lines, and it never gets shorter once a longer line has needed more, so the map stays put.
 */
export default function ReadsSummary({
  text,
  basis,
  periodNote = null,
  spoke = null,
  unmatched = null,
  onSpoke,
}: {
  text: string
  basis: string
  periodNote?: string | null
  spoke?: SpokeSide | null
  unmatched?: SpokeSide | null
  onSpoke?: (next: SpokeSide | null) => void
}) {
  const ref = useRef<HTMLParagraphElement>(null)
  const tallest = useRef(0)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const h = el.getBoundingClientRect().height
    if (h > tallest.current + 0.5) {
      tallest.current = h
      el.style.minHeight = `${h}px`
    }
  })
  return (
    <p ref={ref} className="basis-full min-h-[2.75em] text-sm leading-snug text-stone-800 [text-wrap:pretty]" data-reads-headline="" aria-live="polite">
      {text} <HowCalculated caption={{ basis }} />
      {periodNote ? (
        <span className="ml-2 text-xs text-stone-600" data-reads-period-note="">
          {periodNote}
        </span>
      ) : null}
      {/* #3307: the filter's chip, with the one click that puts everyone back. */}
      {spoke && onSpoke ? (
        <span className="ml-2 inline-flex items-center gap-1 rounded-full border border-stone-300 bg-white px-2 py-0.5 text-xs text-stone-800" data-spoke-filter={spoke}>
          Only people who spoke {spoke}
          <button type="button" className="rounded px-1 font-bold leading-none text-stone-700 hover:bg-stone-100" aria-label="Show everyone" onClick={() => onSpoke(null)}>
            <span aria-hidden="true">✕</span>
          </button>
        </span>
      ) : null}
      {/* #3530: the filter asked for matches no one here, so the map shows everyone; the ✕ clears it from the URL. */}
      {!spoke && unmatched && onSpoke ? (
        <span className="ml-2 inline-flex items-center gap-1 rounded-full border border-stone-300 bg-stone-50 px-2 py-0.5 text-xs text-stone-700" data-spoke-unmatched={unmatched}>
          No one here spoke {unmatched} it, so the map shows everyone
          <button type="button" className="rounded px-1 font-bold leading-none text-stone-700 hover:bg-stone-100" aria-label="Clear the filter" onClick={() => onSpoke(null)}>
            <span aria-hidden="true">✕</span>
          </button>
        </span>
      ) : null}
    </p>
  )
}

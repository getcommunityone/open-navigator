import { useLayoutEffect, useRef } from 'react'
import HowCalculated from '../stance/HowCalculated'

/**
 * #3077: the plain-words line over a topic map that says what the checked meeting reads show for the place (or the county
 * under the pointer), with the ⓘ that says what was read, what a side is, the source and what isn't read yet (#2597, #2708).
 *
 * #3275 (owner: "text resizing ... causing the mouse to gyrate on mouse over"): the line sits over the map, so a change in
 * its height moves the map under a still pointer, onto a neighbouring place whose line has the other length, and back. It
 * reserves two lines, and it never gets shorter once a longer line has needed more, so the map stays put.
 */
export default function ReadsSummary({ text, basis }: { text: string; basis: string }) {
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
    </p>
  )
}

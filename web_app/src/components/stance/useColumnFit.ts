import { useEffect, useState, type RefObject } from 'react'

/** Desktop and tablet: the width at and above which stance.css puts a screen's text beside its figure. */
const WIDE = '(min-width: 768px)'
/** The class on a block folded behind "More on this screen" (the phone fit uses `fit-hidden`; the two never meet). */
export const FOLDED = 'fit-folded'
/** What stays whatever the height: the eyebrow card, the headline with its line, the nav row, the broaden control, the summary. */
const KEPT = '.stance-card, .stance-head, .stance-nav, .stance-broaden, .story-summary, .stance-screen-more, .stance-left-more, .stance-lede--more, .stance-vote .stance-qblock, [data-fit-keep]'
/** A unit is not taken apart below this: a line of text, a control, a list row. */
const WHOLE = 'section, .stance-qblock, p, li, button, a, svg, canvas, table, figure, h1, h2, h3, h4, h5, h6'

/**
 * Fit a story screen's text column to a short desktop window (#1940, owner screenshot 5 Dec 2026: the Overview's column
 * scrolled inside itself and a line was cut). The column keeps its headline; when its content is taller than the column, the
 * lowest blocks wait behind "More on this screen" (the last first: "Across the U.S.", then the later findings, then the
 * counting notes), only as many as it takes, so nothing is cut and nothing scrolls at rest. `more` true shows everything,
 * scrolling inside the column as before. Returns whether anything is waiting. A phone is fitted by `useScreenFit`.
 */
export function useColumnFit(leftRef: RefObject<HTMLElement | null>, active: boolean, more: boolean, deps: unknown): boolean {
  const [hasMore, setHasMore] = useState(false)
  useEffect(() => {
    const left = leftRef.current
    const section = left?.closest('section') ?? null
    if (!section || !left || typeof window === 'undefined' || !window.matchMedia) return
    const mq = window.matchMedia(WIDE)
    let frame = 0
    const clear = () => left.querySelectorAll(`.${FOLDED}`).forEach((e) => e.classList.remove(FOLDED))
    const isEl = (e: Element): e is HTMLElement => e instanceof HTMLElement
    /** The folding units in reading order: the column's extras, a wrapper taken apart into its parts, a list into its rows. */
    const units = (el: Element, depth = 0): HTMLElement[] =>
      [...el.children].filter(isEl).flatMap((k) => {
        if (k.matches(KEPT) || k.getBoundingClientRect().height === 0) return []
        const parts = [...k.children].filter((c) => isEl(c) && c.getBoundingClientRect().height > 0)
        if (depth < 3 && (k.matches('ol, ul') || (parts.length > 1 && !k.matches(WHOLE)))) return units(k, depth + 1)
        return [k]
      })
    const overflows = () => left.scrollHeight > left.clientHeight + 1
    const measure = () => {
      frame = 0
      clear()
      if (!mq.matches || more || !active) {
        setHasMore(false)
        return
      }
      let any = false
      // The "More" button stands in the column when something waits: its room is counted while measuring.
      const btn = left.querySelector<HTMLElement>('.stance-left-more')
      btn?.style.setProperty('display', 'inline-flex')
      if (overflows()) {
        const list = units(left)
        for (let i = list.length - 1; i >= 0 && overflows(); i--) {
          list[i]!.classList.add(FOLDED)
          any = true
        }
        // Past the extras, the headline's line of context is the last thing to wait: the headline itself never does.
        if (overflows()) {
          for (const lede of left.querySelectorAll<HTMLElement>('.stance-head > .stance-lede')) {
            if (!overflows()) break
            lede.classList.add(FOLDED)
            any = true
          }
        }
        // Last of all, the eyebrow card above the headline: a window this short has no room for a label over the headline.
        if (overflows()) {
          for (const card of left.querySelectorAll<HTMLElement>(':scope > .stance-card')) {
            card.classList.add(FOLDED)
            any = true
          }
        }
        // A wrapper left with nothing showing goes too: no empty box with its padding or heading.
        for (const w of [...left.querySelectorAll<HTMLElement>('.stance-title-across, ol')].reverse()) {
          const rows = [...w.children].filter(isEl)
          if (rows.length > 0 && rows.every((r) => r.classList.contains(FOLDED) || r.getBoundingClientRect().height === 0)) w.classList.add(FOLDED)
        }
      }
      btn?.style.removeProperty('display')
      setHasMore(any)
    }
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(measure)
    }
    measure()
    // The grid has the screen's height whatever the column holds, so folding cannot feed back into this observer.
    const grid = section.querySelector('.stance-grid')
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(schedule) : null
    if (grid) ro?.observe(grid)
    const mo = typeof MutationObserver !== 'undefined' ? new MutationObserver(schedule) : null
    mo?.observe(left, { childList: true, subtree: true, characterData: true })
    window.addEventListener('resize', schedule)
    mq.addEventListener?.('change', schedule)
    const lates = [600, 1500, 3000].map((ms) => window.setTimeout(schedule, ms))
    return () => {
      ro?.disconnect()
      mo?.disconnect()
      window.removeEventListener('resize', schedule)
      mq.removeEventListener?.('change', schedule)
      lates.forEach((t) => window.clearTimeout(t))
      if (frame) cancelAnimationFrame(frame)
      clear()
    }
  }, [leftRef, active, more, deps])
  return hasMore
}

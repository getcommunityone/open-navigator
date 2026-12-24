import { useEffect, useState, type RefObject } from 'react'

/** Desktop and tablet: the width at and above which stance.css puts a screen's text beside its figure. */
const WIDE = '(min-width: 768px)'
/** The class on a block folded behind "More on this screen" (the phone fit uses `fit-hidden`; the two never meet). */
export const FOLDED = 'fit-folded'
/** What stays whatever the height: the eyebrow card, the headline with its line, the nav row, the broaden control, the summary.
 *  The "More below" line stays too: folding it would hide the cue and feed the column's own observer (#4084). */
const KEPT = '.stance-card, .stance-head, .stance-nav, .stance-broaden, .story-summary, .stance-screen-more, .stance-left-more, .stance-more-below, .stance-lede--more, .stance-vote .stance-qblock, [data-fit-keep]'
/** A unit is not taken apart below this: a line of text, a control, a list row. */
const WHOLE = 'section, .stance-qblock, p, li, button, a, svg, canvas, table, figure, h1, h2, h3, h4, h5, h6'
const MORE_BELOW = 'stance-more-below'

type ColumnNode = { nodeType: number; classList?: { contains(name: string): boolean } }
type ColumnMutation = { addedNodes: ArrayLike<ColumnNode>; removedNodes: ArrayLike<ColumnNode> }

function isMoreBelowLine(node: ColumnNode): boolean {
  return node.nodeType === 1 && node.classList?.contains(MORE_BELOW) === true
}

function mutationIsOnlyMoreBelow(record: ColumnMutation): boolean {
  const nodes = Array.from(record.addedNodes).concat(Array.from(record.removedNodes))
  return nodes.length > 0 && nodes.every(isMoreBelowLine)
}

/**
 * Run `check` for a column mutation, except when the only change is the "More below" line appearing or
 * disappearing. That line is rendered inside the column it describes, so checking it again loops (#4084).
 */
export function noteColumnMutation(records: ReadonlyArray<ColumnMutation>, check: () => void): void {
  if (records.length === 0 || records.some((record) => !mutationIsOnlyMoreBelow(record))) check()
}

/**
 * Whether a column still has content below the fold (#1678). `lineBox` is the "More below" line's own height
 * (and the gap above it), so the line showing cannot flip this answer (#4084).
 */
export function contentStillBelow(scrollHeight: number, clientHeight: number, scrollTop: number, lineBox: number): boolean {
  const height = scrollHeight - (lineBox > 0 ? lineBox : 0)
  return height > clientHeight + 8 && scrollTop + clientHeight < height - 8
}

const HEADING = 'h1, h2, h3, h4, h5, h6'
const shownNow = (el: HTMLElement) => !el.classList.contains(FOLDED) && el.getBoundingClientRect().height > 0

/**
 * A wrapper left with nothing showing goes too: no empty box with its padding or heading. A heading is not content, so
 * "Across the U.S." over folded points folds with them (#4503). Lists first, then the box around them.
 */
export function foldEmptyWrappers(left: HTMLElement, isShown: (el: HTMLElement) => boolean = shownNow): void {
  for (const w of [...left.querySelectorAll<HTMLElement>('.stance-title-across, ol')].reverse()) {
    const rows = [...w.children].filter((c): c is HTMLElement => c.nodeType === 1 && !c.matches(HEADING))
    if (rows.length > 0 && rows.every((r) => !isShown(r))) w.classList.add(FOLDED)
  }
}

/**
 * What the figure column may leave behind "More on this screen" (#5281): whatever comes after its first chart, in reading
 * order. The chart itself and everything above it (its controls) always stay. A column with no chart folds nothing.
 */
export function afterFigure(column: HTMLElement): HTMLElement[] {
  const out: HTMLElement[] = []
  let el = column.querySelector<HTMLElement>('.chart-frame')
  while (el && el !== column) {
    for (let next = el.nextElementSibling; next; next = next.nextElementSibling) {
      const k = next as HTMLElement
      if (!k.matches(KEPT) && k.getBoundingClientRect().height > 0) out.push(k)
    }
    el = el.parentElement
  }
  return out
}

/**
 * Fit a story screen's text column to a short desktop window (#1940, owner screenshot 5 Dec 2026: the Overview's column
 * scrolled inside itself and a line was cut). The column keeps its headline; when its content is taller than the column, the
 * lowest blocks wait behind "More on this screen" (the last first: "Across the U.S.", then the later findings, then the
 * counting notes), only as many as it takes, so nothing is cut and nothing scrolls at rest. `more` true shows everything,
 * scrolling inside the column as before. Returns whether anything is waiting. A phone is fitted by `useScreenFit`.
 */
export function useColumnFit(
  leftRef: RefObject<HTMLElement | null>,
  active: boolean,
  more: boolean,
  deps: unknown,
  /** The figure column folds what follows its chart (#5281); the text column takes its lowest blocks. */
  figure = false,
): boolean {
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
        const list = figure ? afterFigure(left) : units(left)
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
        foldEmptyWrappers(left)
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
    const mo = typeof MutationObserver !== 'undefined' ? new MutationObserver((records) => noteColumnMutation(records, schedule)) : null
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
  }, [leftRef, active, more, deps, figure])
  return hasMore
}

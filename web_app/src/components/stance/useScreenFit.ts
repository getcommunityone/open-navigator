import { useEffect, useState, type RefObject } from 'react'
import { FIT_HEIGHT_ATTR, fitHeightOf } from './chartFitHeight'
import { createLoopGuard } from './fitLoopGuard'
import { partsAfterDrawing, wrapperShowsNothing } from './fitParts'
import { flexCut, largestZoomThatFits } from './fitZoom'

/** Phones only: the width stance.css stacks a screen at. */
const PHONE = '(max-width: 767px)'
/** Room kept for the "More" button under the panel, with the gap above it. */
const MORE_ROOM = 68
/** The smallest a first block is zoomed to before it is left to the "More" view. */
const MIN_ZOOM = 0.55
/** A list is not zoomed under this (#1359): at 55% its rows could not be read. Rows that don't fit wait behind "More". */
const LIST_MIN_ZOOM = 0.75
/** What the fit never takes apart: a drawing, a list or a table, a figure, a chart with its title and key (#1359: split,
 *  the chart could wait behind "More" while its title and key stayed), and a line of text or a control. */
const WHOLE = 'svg, canvas, ul, ol, dl, table, figure, figcaption, li, p, button, a, [data-chart-frame]'
/** The part of a figure that is its point: what is drawn. Parts after it may wait behind "More"; it never does. */
const DRAWING = 'svg, canvas, table'
/** What never waits though it stands after the drawing: the chart's key, the line that says where its numbers come from
 *  and what was left out (it can carry a caveat), and anything a block marks as asked for by the reader. */
const KEPT = '[data-chart-legend], .chart-frame-source, [data-fit-keep]'
/** A block that fits at this zoom or more is zoomed and loses nothing: a tenth smaller keeps a note or a caption on screen
 *  that would otherwise wait behind "More" for the sake of a few pixels. */
const GENTLE_ZOOM = 0.9
/** A zoom chosen within this long of the last one may only go down (see `lastZoom`). */
const ZOOM_BURST_MS = 1500
/** A re-measure within this of the zoom already shown keeps it. */
const ZOOM_KEEP = 0.04
/**
 * The loop guard's limits (`fitLoopGuard.ts`): more than LOOP_MAX_RUNS observer-driven measures inside the window, or more
 * than LOOP_MAX_BURST with no quiet window between any two, is a layout that never settles, and the observers stop.
 * Measures are counted, not observer calls: one change is often reported by both observers. At the earlier limit, six
 * calls in the window, the fit switched itself off during an ordinary load and missed whatever came after (#1724: a
 * block let through before the map had its height, with "More" pushed under the bar).
 */
const LOOP_MAX_RUNS = 12
const LOOP_WINDOW_MS = 2000
const LOOP_MAX_BURST = 40
/** The least a block's flexible part is cut to when the block is still too tall at the smallest zoom (#1724). */
const FLEX_FLOOR_PX = 64

/**
 * Fit one story screen above the fixed bottom bar on a phone (#1290, owner screenshot 27 Nov 2026: "Not fitting on phone by
 * default."). The headline and its line stay; the panel keeps its blocks in order while they fit in the room left above the
 * bar, the first block zoomed down if it alone is too tall; every later block, and the screen's own extras under the panel
 * (the statement, the Overview's notes), wait behind "More" (`more` true shows everything, with scrolling, as before).
 * Returns whether anything is waiting. Nothing is hidden on a wider screen.
 */
export function useScreenFit(sectionRef: RefObject<HTMLElement | null>, rightRef: RefObject<HTMLElement | null>, active: boolean, more: boolean): boolean {
  const [hasMore, setHasMore] = useState(false)
  useEffect(() => {
    const section = sectionRef.current
    const right = rightRef.current
    if (!section || !right || typeof window === 'undefined' || !window.matchMedia) return
    const mq = window.matchMedia(PHONE)
    let frame = 0
    // A zoom changes the width its chart is laid out at, which changes the chart's height, which asks for another zoom (#1415,
    // Sites "spasming" on 360x740 and 375x667: 0.61 / 0.55 / 0.61 ... for ever). A zoom chosen in the last moment only ever
    // goes down, so a burst of re-measures ends at the first zoom that fits; and a burst that goes on is stopped (see `schedule`).
    let lastZoom = 1
    let lastZoomAt = 0

    // Charts that lay themselves out from their box's width are a frame behind it, so what stands in the page after a
    // zoom is the old drawing in the new box (#1731). While this measures, each such chart's <svg> is held at the height it
    // will have once it is drawn for the width it has now (`chartFitHeight`), so every measurement is of the screen as it
    // will be, and the same screen always gets the same zoom. The hold is taken off before the measure ends.
    const pinned = (): SVGSVGElement[] => [...right.querySelectorAll<SVGSVGElement>(`svg[${FIT_HEIGHT_ATTR}]`)]
    const pin = () => {
      for (const svg of pinned()) {
        const chart = fitHeightOf(svg)
        const h = chart ? chart.heightAt(chart.host.clientWidth) : 0
        if (h > 0) svg.style.setProperty('height', `${h}px`)
      }
    }
    const unpin = () => pinned().forEach((svg) => svg.style.removeProperty('height'))
    // Once a measure has set its zoom, each such chart draws itself for the width it now has, in the same frame: left to
    // its own observer it would notice a frame later, and that frame would show the old drawing in the new box. It is asked
    // in a microtask because a measure can run inside React's effects, where a chart may not redraw at once.
    let alive = true
    const resync = () =>
      queueMicrotask(() => {
        if (alive) pinned().forEach((svg) => fitHeightOf(svg)?.resync?.())
      })
    const reset = () => {
      section.querySelectorAll<HTMLElement | SVGElement>('.fit-hidden').forEach((e) => e.classList.remove('fit-hidden'))
      section.querySelectorAll<HTMLElement | SVGElement>('[data-fit-zoom]').forEach((e) => {
        e.style.removeProperty('zoom')
        e.style.removeProperty('--fit-zoom')
        e.style.removeProperty('max-height')
        e.removeAttribute('data-fit-zoom')
      })
      section.querySelectorAll<HTMLElement | SVGElement>('[data-fit-cap]').forEach((e) => {
        e.style.removeProperty('max-height')
        e.removeAttribute('data-fit-cap')
      })
      unpin()
    }
    /** The panel's blocks, in order: a wrapper with several blocks counts as its blocks. A <figure> (a map with its title,
     *  key and notes) is one block: split, its title could stay while the map itself waited behind "More" (#1349). */
    /** An element the fit can hide or zoom: HTML, or a chart's own <svg> (never the shapes inside one). */
    type Block = HTMLElement | SVGSVGElement
    const isBlock = (k: Element): k is Block => k instanceof HTMLElement || k instanceof SVGSVGElement
    /** The wrappers the last measure took apart, outermost first: one whose parts all end up hidden is hidden with them. */
    let split: Block[] = []
    const blocks = (el: Element, room: number, depth = 0): Block[] => {
      const kids = [...el.children].filter((k): k is Block => isBlock(k) && !k.classList.contains('stance-screen-more'))
      return kids.flatMap((k) => {
        const tall = k.getBoundingClientRect().height > room
        const inner = [...k.children].filter((c) => isBlock(c) && c.getBoundingClientRect().height > 0)
        if (tall && depth < 3 && inner.length > 1 && !(k instanceof SVGElement) && !k.matches(WHOLE)) {
          split.push(k)
          return blocks(k, room, depth + 1)
        }
        return [k]
      })
    }
    /** In the page's flow: takes room in its block. A part laid over the chart (a site's record, opened by a tap) takes
     *  none, so hiding it frees nothing, and it must never wait: it is what the reader just asked for. */
    const inFlow = (b: Block) => !/^(absolute|fixed)$/.test(getComputedStyle(b).position)
    /** Inside a chart's frame: what stands after the drawn element (a second drawing, a list of its points). Never its key. */
    const afterDrawingInFrame = (frameEl: Block): Block[] => {
      const out: Block[] = []
      for (let n: Element | null = frameEl.querySelector(DRAWING); n && n !== frameEl; n = n.parentElement) {
        for (let sib = n.nextElementSibling; sib; sib = sib.nextElementSibling) {
          if (isBlock(sib) && !sib.matches(KEPT) && sib.getBoundingClientRect().height > 0 && inFlow(sib)) out.push(sib)
        }
      }
      return out
    }
    /** What a figure or a chart's frame may leave behind "More", in the order it stands: the parts inside the drawing's own
     *  frame that come after what is drawn, then everything after the drawing. */
    const sheddable = (block: Block): Block[] => {
      if (block.matches('[data-chart-frame]')) return afterDrawingInFrame(block)
      const parts = blocks(block, 0).filter((b) => b !== block && b.getBoundingClientRect().height > 0)
      const isDrawing = (b: Block) => b.matches(DRAWING) || b.querySelector(DRAWING) != null
      const drawing = parts.find(isDrawing)
      return [...(drawing && drawing.matches('[data-chart-frame]') ? afterDrawingInFrame(drawing) : []), ...partsAfterDrawing(parts, isDrawing).filter((b) => inFlow(b) && !b.matches(KEPT))]
    }
    /** A wrapper that was taken apart and whose parts all wait is not left behind as an empty box with its padding,
     *  pushing "More" down (#1359). Innermost first, so a wrapper of emptied wrappers goes too. True when one was hidden. */
    const hideEmptied = (): boolean => {
      let any = false
      for (const w of [...split].reverse()) {
        if (w.classList.contains('fit-hidden')) continue
        // Words of its own, outside any child, are something it shows.
        if ([...w.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? '').trim() !== '')) continue
        const parts = [...w.children]
          .filter((c): c is Block => isBlock(c) && !c.classList.contains('stance-screen-more'))
          .map((c) => ({ hidden: c.classList.contains('fit-hidden'), height: c.getBoundingClientRect().height, heading: c.matches('h1,h2,h3,h4,h5,h6') }))
        if (wrapperShowsNothing(parts)) {
          w.classList.add('fit-hidden')
          any = true
        }
      }
      return any
    }
    const measure = () => {
      frame = 0
      reset()
      if (!mq.matches || more || !active) {
        // The zoom has just come off ("More" opened, or another screen is in view): the charts take their width back now.
        resync()
        setHasMore(false)
        return
      }
      let hidden = false
      split = []
      // Before anything is read: the room itself can depend on how tall the panel's content stands.
      pin()
      try {
        // Measured in the screen's own coordinates, as if it sat in its snap place (under the top bars), so a page still
        // landing or mid-swipe measures the same room.
        const bar = document.querySelector('[data-testid="story-bottombar"]')
        const grid = section.querySelector('.stance-grid')
        const sTop = section.getBoundingClientRect().top
        const margin = parseFloat(getComputedStyle(section).scrollMarginTop || '0') || 0
        const barAt = (bar ? bar.getBoundingClientRect().top : window.innerHeight) - margin
        const gridAt = grid
          ? grid.getBoundingClientRect().top - sTop + grid.clientHeight - (parseFloat(getComputedStyle(grid).paddingBottom || '0') || 0)
          : Infinity
        const rightAt = right.getBoundingClientRect().top - sTop
        const top = right.getBoundingClientRect().top
        // The screen's extras after the panel on a phone (statement, notes, broaden is before it and stays).
        const left = section.querySelector('.stance-left')
        for (const el of left ? [...left.children] : []) {
          if (el instanceof HTMLElement && !el.matches('.stance-card, .stance-head, .stance-nav, .stance-broaden, .story-summary') && el.getBoundingClientRect().height > 0) {
            el.classList.add('fit-hidden')
            hidden = true
          }
        }
        const room = Math.min(barAt, gridAt) - rightAt - MORE_ROOM
        const list = blocks(right, room).filter((b) => b.getBoundingClientRect().height > 0)
        // The panel's first real block (not just a heading over it) always stays, zoomed down when it alone is too tall
        // (never under MIN_ZOOM: past that it stays and the screen scrolls, never an empty panel). Blocks after it are then
        // measured again, after the zoom, and wait behind "More" when they run under the bar.
        const heading = (b: Block) => b.matches('p, h1, h2, h3, h4, h5, h6') && b.getBoundingClientRect().height < 60
        let keep = list.findIndex((b) => !heading(b))
        if (keep < 0) keep = list.length - 1
        const primary = list[keep]
        if (primary) {
          let over = primary.getBoundingClientRect().bottom - top - room
          const flex = primary.querySelector<HTMLElement | SVGElement>('[data-fit-flex]')
          // Whether the block draws from its box's width and has told the fit its height at another width (#1731).
          const registered = !(primary instanceof SVGSVGElement) && primary.querySelector(`svg[${FIT_HEIGHT_ATTR}]`) != null
          // A zoom of up to a tenth is tried before anything waits: for a few pixels of overflow, the whole block a little
          // smaller is better than its note or its caption behind "More".
          const gentle = (() => {
            if (!(over > 0 && room > 0)) return true
            if (!registered) {
              const tall = primary.getBoundingClientRect().height
              return tall > 0 && (tall - over) / tall >= GENTLE_ZOOM
            }
            primary.style.setProperty('zoom', String(GENTLE_ZOOM))
            pin()
            const fits = primary.getBoundingClientRect().bottom - top <= room + 0.5
            primary.style.removeProperty('zoom')
            pin()
            return fits
          })()
          // A block can mark detail that goes first when room is short (`data-fit-extra`: the example meetings under each
          // step of the outcomes chain, #1359). Last one first, and only as many as it takes; they wait behind "More".
          if (over > 0 && room > 0 && !gentle) {
            const extras = [...primary.querySelectorAll<HTMLElement>('[data-fit-extra]')].filter((e) => e.getBoundingClientRect().height > 0)
            for (const extra of extras.reverse()) {
              if (over <= 0) break
              extra.classList.add('fit-hidden')
              hidden = true
              over = primary.getBoundingClientRect().bottom - top - room
            }
          }
          // A figure, or a chart's frame, too tall for the room first leaves what stands after its drawing behind "More":
          // the note, the keyboard hint, the caption, the table buttons, a second chart, a list of the chart's points
          // (#1359). Last part first, and only as many as it takes. Kept whole, such a figure was zoomed to its floor and
          // still ran under the bar. The drawing, its key and what stands before it never wait (#1349). A block that names
          // a flexible part gives way by that part instead.
          if (over > 0 && room > 0 && !gentle && primary.matches('figure, [data-chart-frame]') && !flex) {
            for (const part of sheddable(primary).reverse()) {
              if (over <= 0) break
              part.classList.add('fit-hidden')
              hidden = true
              // An emptied wrapper goes with its parts now, so the zoom that follows is chosen for what is left.
              hideEmptied()
              over = primary.getBoundingClientRect().bottom - top - room
            }
          }
          // A block can name the part of itself that gives way first: `data-fit-flex`, with the least height that part may
          // have (#1724, the Over time map). It is drawn shorter before anything is zoomed, because a zoom shrinks the
          // block's words and controls along with the map. Nothing waits behind "More" on that account: the part is whole.
          if (flex && over > 0 && room > 0) {
            const tall = flex.getBoundingClientRect().height
            const cut = flexCut(over, tall, Number(flex.getAttribute('data-fit-flex')) || 0)
            if (cut > 0) {
              flex.style.setProperty('max-height', `${Math.floor(tall - cut)}px`)
              flex.setAttribute('data-fit-cap', '')
              over = primary.getBoundingClientRect().bottom - top - room
            }
          }
          if (over > 0 && room > 0) {
            const h = primary.getBoundingClientRect().height
            // A block that holds such a chart changes shape under the zoom (a wider box, more squares to a row), so its
            // height is not in proportion: the zoom is found by laying the block out at a few candidates (#1731). Anything
            // else keeps its shape, and the zoom is the proportion.
            const reflows = registered
            // Every chart in the block has to have registered for the search's answer to be the same each time: one that
            // has not is measured as it stands, a frame late, and keeps the burst rule.
            const settled = reflows && primary.querySelector(`svg.sc-svg:not([${FIT_HEIGHT_ATTR}])`) == null
            const fitsAt = (zoom: number) => {
              primary.style.setProperty('zoom', String(zoom))
              pin()
              return primary.getBoundingClientRect().bottom - top <= room + 0.5
            }
            const isList = primary.matches('ol, ul')
            const floor = isList ? LIST_MIN_ZOOM : MIN_ZOOM
            let z = reflows ? largestZoomThatFits(fitsAt, floor) : Math.max(floor, (h - over) / h)
            if (reflows) primary.style.removeProperty('zoom')
            // The search allows the block half a pixel. One that fits within it is left as it is: no zoom, and nothing
            // waiting behind "More" on its account.
            if (z < 1) {
              const now = performance.now()
              // The burst rule and the keep rule are for a block measured as it stands, whose chart may still be drawn for
              // another width (#1415). A zoom found by the search is the same every time it is asked for, so it is taken as
              // it is: held to an earlier, smaller one it would stay too small after the screen's parts had arrived (#1359).
              if (!settled) {
                if (now - lastZoomAt < ZOOM_BURST_MS) z = Math.min(z, lastZoom)
                // A late re-measure that lands within a few percent of the zoom already shown keeps it: no visible nudge.
                else if (lastZoom < 1 && Math.abs(z - lastZoom) < ZOOM_KEEP) z = lastZoom
              }
              lastZoom = z
              lastZoomAt = now
              // A chart's <svg> is as wide as its column, so zoom leaves its height alone: cap its height instead (its viewBox
              // keeps the drawing whole). Anything else is zoomed.
              if (primary instanceof SVGSVGElement) primary.style.setProperty('max-height', `${Math.floor(h * z)}px`)
              else {
                // Down to a hundredth. The small addition keeps a zoom that is already one (0.58) from landing on the one below.
                const zoom = Math.floor(z * 100 + 1e-6) / 100
                primary.style.setProperty('zoom', String(zoom))
                // Published so a block's touch controls can undo the zoom and keep their 44px size (#1698).
                primary.style.setProperty('--fit-zoom', String(zoom))
                // The blocks after this one are measured next: with the chart at the height it will have under this zoom.
                pin()
              }
              primary.setAttribute('data-fit-zoom', '')
              hidden = true
              // Still too tall at this zoom (it is at its floor): the flexible part gives up what is left, down to a
              // floor of its own, so the block's controls end above the bar. Measured inside the zoom, where a pixel
              // on screen is 1 / zoom of the part's own.
              if (flex) {
                const still = primary.getBoundingClientRect().bottom - top - room
                const scale = primary instanceof SVGSVGElement ? 1 : Math.floor(z * 100 + 1e-6) / 100
                const tallNow = parseFloat(flex.style.maxHeight || '') || flex.getBoundingClientRect().height / scale
                const cut = flexCut(still / scale, tallNow, FLEX_FLOOR_PX)
                if (cut > 0) {
                  flex.style.setProperty('max-height', `${Math.floor(tallNow - cut)}px`)
                  flex.setAttribute('data-fit-cap', '')
                }
              }
            }
          }
        }
        // A list still too tall at its smallest zoom keeps its first rows: the rows that end past the room wait behind
        // "More", last row first, and one row always stays (#1359).
        let firstRow: Block | null = null
        if (primary && primary.matches('ol, ul')) {
          const rows = [...primary.children].filter((r): r is Block => isBlock(r) && r.getBoundingClientRect().height > 0)
          firstRow = rows[0] ?? null
          for (let i = rows.length - 1; i > 0 && primary.getBoundingClientRect().bottom - top > room; i--) {
            rows[i]!.classList.add('fit-hidden')
            hidden = true
          }
        }
        list.forEach((b, i) => {
          if (i <= keep) return
          if (b.getBoundingClientRect().bottom - top > room) {
            b.classList.add('fit-hidden')
            hidden = true
          }
        })
        // Still too tall at the smallest zoom: inside it, keep its first real block and send the rest behind "More" too.
        // A figure has already left what stands after its drawing (above); past that it stays and the screen scrolls.
        // For a list down to one row, the same inside that row.
        // Nor a chart's frame: taken apart here, its key or its drawing could wait while its title stayed.
        const tooTall = primary && !primary.matches('figure, [data-chart-frame]') && primary.getBoundingClientRect().bottom - top > room ? (firstRow ?? primary) : null
        if (tooTall && !(tooTall === primary && primary.matches('ol, ul'))) {
          const inner = blocks(tooTall, 0).filter((b) => b !== tooTall && b.getBoundingClientRect().height > 0)
          const firstReal = inner.findIndex((b) => !heading(b))
          inner.forEach((b, i) => {
            if (i <= firstReal) return
            if (b.getBoundingClientRect().bottom - top > room) {
              b.classList.add('fit-hidden')
              hidden = true
            }
          })
        }
        if (hideEmptied()) hidden = true
      } finally {
        // Whatever went wrong while measuring, no chart is left held at a height.
        unpin()
      }
      resync()
      setHasMore(hidden)
    }
    // A re-measure after our own change lands on the same result and the same size, so the observers settle.
    const guard = createLoopGuard({ maxInWindow: LOOP_MAX_RUNS, windowMs: LOOP_WINDOW_MS, maxInBurst: LOOP_MAX_BURST })
    let frozen = false
    const schedule = () => {
      if (frame || frozen) return
      frame = requestAnimationFrame(measure)
    }
    /** A measure asked for by an observer: counted, so a layout that never settles is found. Returns false once it is. */
    const count = (): boolean => {
      if (frame) return true // already on its way: the same change, reported twice
      return guard.allow(performance.now())
    }
    // What the size and content observers ask for: a screen that keeps asking (a layout that never settles) is left as it is.
    const observed = () => {
      if (!count()) {
        frozen = true
        ro?.disconnect()
        mo?.disconnect()
        return
      }
      schedule()
    }
    // A real change of the window starts over.
    const rescheduleAll = () => {
      frozen = false
      guard.reset()
      if (ro && !frozen) {
        ro.disconnect()
        ro.observe(right)
        if (head) ro.observe(head)
      }
      if (mo) {
        mo.disconnect()
        mo.observe(right, { childList: true, subtree: true })
      }
      schedule()
    }
    measure()
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(observed) : null
    ro?.observe(right)
    // The headline over the panel sets how much room the panel has: when it arrives late and takes another line, the fit
    // measures again (#1731). The fit never changes the headline itself, so this cannot feed back.
    const head = section.querySelector('.stance-head')
    if (head) ro?.observe(head)
    const mo = typeof MutationObserver !== 'undefined' ? new MutationObserver(observed) : null
    mo?.observe(right, { childList: true, subtree: true })
    window.addEventListener('resize', rescheduleAll)
    mq.addEventListener?.('change', rescheduleAll)
    // Late layout (fonts, the screen sliding in): measure again once things settle.
    const lates = [600, 1500, 3000].map((ms) =>
      window.setTimeout(schedule, ms),
    )
    return () => {
      alive = false
      ro?.disconnect()
      mo?.disconnect()
      window.removeEventListener('resize', rescheduleAll)
      mq.removeEventListener?.('change', rescheduleAll)
      lates.forEach((t) => window.clearTimeout(t))
      if (frame) cancelAnimationFrame(frame)
      reset()
    }
  }, [sectionRef, rightRef, active, more])
  return hasMore
}

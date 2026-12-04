import { useEffect, useState, type RefObject } from 'react'
import { FIT_HEIGHT_ATTR, fitHeightOf } from './chartFitHeight'
import { createLoopGuard } from './fitLoopGuard'
import { flexCut, largestZoomThatFits } from './fitZoom'

/** Phones only: the width stance.css stacks a screen at. */
const PHONE = '(max-width: 767px)'
/** Room kept for the "More" button under the panel, with the gap above it. */
const MORE_ROOM = 64
/** The smallest a first block is zoomed to before it is left to the "More" view. */
const MIN_ZOOM = 0.55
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
    const blocks = (el: Element, room: number, depth = 0): Block[] => {
      const kids = [...el.children].filter((k): k is Block => isBlock(k) && !k.classList.contains('stance-screen-more'))
      return kids.flatMap((k) => {
        const tall = k.getBoundingClientRect().height > room
        const inner = [...k.children].filter((c) => isBlock(c) && c.getBoundingClientRect().height > 0)
        return tall && depth < 3 && inner.length > 1 && !(k instanceof SVGElement) && !k.matches('svg, canvas, ul, ol, dl, table, figure')
          ? blocks(k, room, depth + 1)
          : [k]
      })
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
          // A block can name the part of itself that gives way first: `data-fit-flex`, with the least height that part may
          // have (#1724, the Over time map). It is drawn shorter before anything is zoomed, because a zoom shrinks the
          // block's words and controls along with the map. Nothing waits behind "More" on that account: the part is whole.
          const flex = primary.querySelector<HTMLElement | SVGElement>('[data-fit-flex]')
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
            const reflows = !(primary instanceof SVGSVGElement) && primary.querySelector(`svg[${FIT_HEIGHT_ATTR}]`) != null
            const fitsAt = (zoom: number) => {
              primary.style.setProperty('zoom', String(zoom))
              pin()
              return primary.getBoundingClientRect().bottom - top <= room + 0.5
            }
            let z = reflows ? largestZoomThatFits(fitsAt, MIN_ZOOM) : Math.max(MIN_ZOOM, (h - over) / h)
            if (reflows) primary.style.removeProperty('zoom')
            // The search allows the block half a pixel. One that fits within it is left as it is: no zoom, and nothing
            // waiting behind "More" on its account.
            if (z < 1) {
              const now = performance.now()
              if (now - lastZoomAt < ZOOM_BURST_MS) z = Math.min(z, lastZoom)
              // A late re-measure that lands within a few percent of the zoom already shown keeps it: no visible nudge.
              else if (lastZoom < 1 && Math.abs(z - lastZoom) < ZOOM_KEEP) z = lastZoom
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
        list.forEach((b, i) => {
          if (i <= keep) return
          if (b.getBoundingClientRect().bottom - top > room) {
            b.classList.add('fit-hidden')
            hidden = true
          }
        })
        // Still too tall at the smallest zoom: inside it, keep its first real block and send the rest behind "More" too.
        // A figure is never split (#1349): it stays whole at the smallest zoom and the screen scrolls.
        if (primary && !primary.matches('figure') && primary.getBoundingClientRect().bottom - top > room) {
          const inner = blocks(primary, 0).filter((b) => b !== primary && b.getBoundingClientRect().height > 0)
          const firstReal = inner.findIndex((b) => !heading(b))
          inner.forEach((b, i) => {
            if (i <= firstReal) return
            if (b.getBoundingClientRect().bottom - top > room) {
              b.classList.add('fit-hidden')
              hidden = true
            }
          })
        }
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

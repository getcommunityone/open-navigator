import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { chartWidthOf } from './chartSettle'

/**
 * The width of a chart's host element, kept current with a ResizeObserver (the reference's layout-on-resize).
 * `ref` is a callback ref, so a host that mounts later (after a loading state) is still measured.
 *
 * The first reading is taken in a layout effect, so the first painted layout already uses the real width (#1731). A reading
 * of 0 (the host is hidden or not laid out) keeps the last real width; `fallback` is only for a render with no host at all.
 *
 * `sync` reads the width now and draws for it before returning. The observer above notices a new width one frame late;
 * code that has just changed the host's width itself (the phone fit's zoom, #1731) calls `sync` so the chart is drawn for
 * it in the same frame. It must not be called while React is rendering or committing.
 */
export function useChartWidth<T extends HTMLElement>(fallback = 540) {
  const [el, setEl] = useState<T | null>(null)
  const [width, setWidth] = useState(fallback)
  // The host's width on screen. It is `width` unless an ancestor is zoomed (the phone fit, #1359): a host 340px wide on
  // screen inside a 0.55 zoom is 618 of its own pixels wide. A chart draws for `width` and chooses its phone or wide form
  // by this one, so a zoom never turns a phone into a wide screen.
  const [screenWidth, setScreenWidth] = useState(fallback)
  const node = useRef<T | null>(null)
  const ref = useCallback((n: T | null) => {
    node.current = n
    setEl(n)
  }, [])
  const frame = useRef(0)
  const lastReal = useRef<number | null>(null)
  const sync = useCallback(() => {
    const host = node.current
    if (!host || !(host.clientWidth > 0)) return
    const w = chartWidthOf(host.clientWidth, lastReal.current, fallback)
    lastReal.current = w
    const onScreen = Math.round(host.getBoundingClientRect().width) || w
    flushSync(() => {
      setWidth(w)
      setScreenWidth(onScreen)
    })
  }, [fallback])
  useLayoutEffect(() => {
    if (!el) return
    const read = () => {
      const w = chartWidthOf(el.clientWidth, lastReal.current, fallback)
      if (el.clientWidth > 0) lastReal.current = w
      setWidth(w)
      setScreenWidth(el.clientWidth > 0 ? Math.round(el.getBoundingClientRect().width) || w : w)
    }
    read()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => {
      cancelAnimationFrame(frame.current)
      frame.current = requestAnimationFrame(read)
    })
    ro.observe(el)
    return () => {
      ro.disconnect()
      cancelAnimationFrame(frame.current)
    }
  }, [el, fallback])
  return { ref, width, sync, screenWidth }
}

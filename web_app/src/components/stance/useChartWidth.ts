import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { chartWidthOf } from './chartSettle'

/**
 * The width of a chart's host element, kept current with a ResizeObserver (the reference's layout-on-resize).
 * `ref` is a callback ref, so a host that mounts later (after a loading state) is still measured.
 *
 * The first reading is taken in a layout effect, so the first painted layout already uses the real width (#1731). A reading
 * of 0 (the host is hidden or not laid out) keeps the last real width; `fallback` is only for a render with no host at all.
 */
export function useChartWidth<T extends HTMLElement>(fallback = 540) {
  const [el, setEl] = useState<T | null>(null)
  const [width, setWidth] = useState(fallback)
  const ref = useCallback((node: T | null) => setEl(node), [])
  const frame = useRef(0)
  const lastReal = useRef<number | null>(null)
  useLayoutEffect(() => {
    if (!el) return
    const read = () => {
      const w = chartWidthOf(el.clientWidth, lastReal.current, fallback)
      if (el.clientWidth > 0) lastReal.current = w
      setWidth(w)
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
  return { ref, width }
}

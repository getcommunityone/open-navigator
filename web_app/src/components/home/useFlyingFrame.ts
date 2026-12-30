import { useLayoutEffect, useRef, type RefObject } from 'react'
import { HERO_ZOOM_MS, easeInOutCubic, readViewBox, smoothViewBoxPath, type ViewBox } from '../../utils/heroZoom'

/** A frame as the camera writes it, to a thousandth of a map unit: a county-wide view is only a few units across (#5638). */
export const frameKey = (b: ViewBox) => b.map((n) => Math.round(n * 1000) / 1000).join(' ')

/**
 * #2420: the home shape map's camera. The `<svg>` keeps one constant `viewBox` prop, and this hook moves the real attribute:
 * to `target` at once the first time (a deep link lands on its state), then by one eased van Wijk flight of about 700 ms
 * (the Data Explorer's camera, `smoothViewBoxPath`) every time `target` changes. A flight cut short by another starts from
 * where the camera is. `reduced` (the reader asked for less motion) jumps. `ready` is false until the svg is mounted.
 */
export function useFlyingFrame(svgRef: RefObject<SVGSVGElement | null>, target: ViewBox, reduced: boolean, ready: boolean, opts: { flyIn?: boolean; onSettled?: () => void; onFrame?: (width: number, target: number) => void } = {}): void {
  // #2431: `flyIn` starts the first flight from the svg's own frame (the country) instead of landing on the target.
  const placed = useRef(Boolean(opts.flyIn))
  const settled = useRef(opts.onSettled)
  settled.current = opts.onSettled
  // #5638: told the camera's width at every step of a flight, so marks can keep their size on screen on the way.
  const moved = useRef(opts.onFrame)
  moved.current = opts.onFrame
  const raf = useRef(0)
  const key = frameKey(target)
  useLayoutEffect(() => {
    const svg = svgRef.current
    if (!ready || !svg) return
    window.cancelAnimationFrame(raf.current)
    const from = readViewBox(svg)
    const land = () => {
      svg.setAttribute('viewBox', key)
      svg.removeAttribute('data-hero-zoom')
      moved.current?.(target[2], target[2])
      settled.current?.()
    }
    if (!placed.current || reduced || !from || typeof window.requestAnimationFrame !== 'function') {
      placed.current = true
      land()
      return
    }
    if (frameKey(from) === key) {
      settled.current?.()
      return
    }
    const at = smoothViewBoxPath(from, target)
    const start = performance.now()
    svg.setAttribute('data-hero-zoom', '1')
    moved.current?.(from[2], target[2])
    const frame = (now: number) => {
      const t = (now - start) / HERO_ZOOM_MS
      if (t >= 1 || !svg.isConnected) return land()
      const view = at(easeInOutCubic(t))
      svg.setAttribute('viewBox', frameKey(view))
      moved.current?.(view[2], target[2])
      raf.current = window.requestAnimationFrame(frame)
    }
    raf.current = window.requestAnimationFrame(frame)
    return () => window.cancelAnimationFrame(raf.current)
    // `target` is read through `key`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, reduced, ready])
}

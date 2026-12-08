import { useLayoutEffect, useRef, type RefObject } from 'react'
import { HERO_ZOOM_MS, easeInOutCubic, readViewBox, smoothViewBoxPath, type ViewBox } from '../../utils/heroZoom'

const fmt = (b: ViewBox) => b.map((n) => Math.round(n * 100) / 100).join(' ')

/**
 * #2420: the home shape map's camera. The `<svg>` keeps one constant `viewBox` prop, and this hook moves the real attribute:
 * to `target` at once the first time (a deep link lands on its state), then by one eased van Wijk flight of about 700 ms
 * (the Data Explorer's camera, `smoothViewBoxPath`) every time `target` changes. A flight cut short by another starts from
 * where the camera is. `reduced` (the reader asked for less motion) jumps. `ready` is false until the svg is mounted.
 */
export function useFlyingFrame(svgRef: RefObject<SVGSVGElement | null>, target: ViewBox, reduced: boolean, ready: boolean, opts: { flyIn?: boolean; onSettled?: () => void } = {}): void {
  // #2431: `flyIn` starts the first flight from the svg's own frame (the country) instead of landing on the target.
  const placed = useRef(Boolean(opts.flyIn))
  const settled = useRef(opts.onSettled)
  settled.current = opts.onSettled
  const raf = useRef(0)
  const key = fmt(target)
  useLayoutEffect(() => {
    const svg = svgRef.current
    if (!ready || !svg) return
    window.cancelAnimationFrame(raf.current)
    const from = readViewBox(svg)
    const land = () => {
      svg.setAttribute('viewBox', key)
      svg.removeAttribute('data-hero-zoom')
      settled.current?.()
    }
    if (!placed.current || reduced || !from || typeof window.requestAnimationFrame !== 'function') {
      placed.current = true
      land()
      return
    }
    if (fmt(from) === key) {
      settled.current?.()
      return
    }
    const at = smoothViewBoxPath(from, target)
    const start = performance.now()
    svg.setAttribute('data-hero-zoom', '1')
    const frame = (now: number) => {
      const t = (now - start) / HERO_ZOOM_MS
      if (t >= 1 || !svg.isConnected) return land()
      svg.setAttribute('viewBox', fmt(at(easeInOutCubic(t))))
      raf.current = window.requestAnimationFrame(frame)
    }
    raf.current = window.requestAnimationFrame(frame)
    return () => window.cancelAnimationFrame(raf.current)
    // `target` is read through `key`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, reduced, ready])
}

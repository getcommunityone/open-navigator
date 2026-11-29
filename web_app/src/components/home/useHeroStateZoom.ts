import { useEffect, useLayoutEffect, useRef } from 'react'
import { flyViewBox, readViewBox, type ViewBox } from '../../utils/heroZoom'

const PANEL_MAP = '#home-story-panel .home-story-map'
/** How long a zoom waits for the new map to draw (its counts may still be loading) before it gives up and just shows it. */
const WAIT_MS = 3000

/** The hero's drawn map `<svg>`: the national box map once its grid is ready, or a state's county map or outline. */
function heroSvg(want: 'national' | 'state' | 'any'): SVGSVGElement | null {
  const map = document.querySelector(PANEL_MAP)
  if (!map) return null
  const national = 'svg[data-national-grid="ready"]'
  const state = 'svg[data-map="county"], svg[data-zoom]'
  const svg = map.querySelector<SVGSVGElement>(want === 'national' ? national : want === 'state' ? state : `${national}, ${state}`)
  if (!svg) return null
  const r = svg.getBoundingClientRect()
  return r.width > 0 && r.height > 0 ? svg : null
}

/**
 * The home hero's place change as the Data Explorer's camera flight (#1550). National -> state flies from the whole
 * country into the state; state -> national pulls back from the state to the country; state -> state pans across. The
 * national map and the state maps share the Albers coordinate space, so the new map's viewBox starts at the old map's
 * frame. Under reduced motion, or with no old frame to start from, the map crossfades instead.
 */
export function useHeroStateZoom(placeKey: string, stateCode: string | null, reduced: boolean): void {
  // The old map's frame (its viewBox), read after every render, since the old map is gone by the time the place changes.
  const lastFrame = useRef<ViewBox | null>(null)
  const prevKey = useRef(placeKey)
  const seq = useRef(0)
  const cancel = useRef<(() => void) | null>(null)

  useLayoutEffect(() => {
    if (prevKey.current === placeKey) return
    prevKey.current = placeKey
    const mine = ++seq.current
    cancel.current?.()
    cancel.current = null
    const from = lastFrame.current

    if (reduced || !from) {
      const m = document.querySelector<HTMLElement>(PANEL_MAP)
      if (!m) return
      m.removeAttribute('data-xfade')
      void m.offsetWidth
      m.setAttribute('data-xfade', '1')
      return
    }

    const started = performance.now()
    const step = () => {
      if (mine !== seq.current) return
      const svg = heroSvg(stateCode ? 'state' : 'national')
      if (!svg) {
        if (performance.now() - started < WAIT_MS) window.requestAnimationFrame(step)
        return
      }
      const to = readViewBox(svg)
      if (!to) return
      // The resting frame is where this flight lands; the next change starts from it (no render may follow the landing).
      lastFrame.current = to
      if (to.every((n, i) => Math.abs(n - from[i]!) < 0.5)) return
      cancel.current = flyViewBox(svg, from)
    }
    // Check this frame first (the new map may already be drawn), so the flight's first frame is set before it paints.
    step()
  }, [placeKey, stateCode, reduced])

  // Remember the map's frame after every render. Declared after the zoom so that, in the commit that changes the place,
  // the zoom reads the old map's frame before this overwrites it with the new one. A frame mid-flight is not a resting one.
  useLayoutEffect(() => {
    const svg = heroSvg('any')
    if (!svg || svg.hasAttribute('data-hero-zoom')) return
    const vb = readViewBox(svg)
    if (vb) lastFrame.current = vb
  })

  useEffect(() => () => cancel.current?.(), [])
}

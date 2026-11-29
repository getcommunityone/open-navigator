import { useEffect, useLayoutEffect, useRef } from 'react'
import { flyViewBox, readViewBox, type ViewBox } from '../../utils/heroZoom'

const PANEL_MAP = '#home-story-panel .home-story-map'
/** How long a zoom waits for the new map to draw (its counts may still be loading) before it gives up and just shows it. */
const WAIT_MS = 3000
const PENDING = 'data-hero-zoom-pending'

/**
 * The hero's drawn map `<svg>` with every box mounted (`data-grid-complete`): the national box map, or a state's county map
 * or outline. A map still mounting its boxes is not returned, so a zoom never plays against a half-drawn grid.
 */
function heroSvg(want: 'national' | 'state' | 'any'): SVGSVGElement | null {
  const map = document.querySelector(PANEL_MAP)
  if (!map) return null
  const national = 'svg[data-national-grid][data-grid-complete]'
  const state = 'svg[data-map="county"][data-grid-complete], svg[data-zoom][data-grid-complete]'
  const svg = map.querySelector<SVGSVGElement>(want === 'national' ? national : want === 'state' ? state : `${national}, ${state}`)
  if (!svg) return null
  const r = svg.getBoundingClientRect()
  return r.width > 0 && r.height > 0 ? svg : null
}

function crossfade(): void {
  const m = document.querySelector<HTMLElement>(PANEL_MAP)
  if (!m) return
  m.removeAttribute('data-xfade')
  void m.offsetWidth
  m.setAttribute('data-xfade', '1')
}

/**
 * The home hero's place change as the Data Explorer's camera flight (#1550). National -> state flies from the whole
 * country into the state; state -> national pulls back from the state to the country. The national map and the state
 * maps share the Albers coordinate space, so the new map's viewBox starts at the old map's frame. Any other change (state
 * -> state, a city in the state) crossfades, as does every change under reduced motion or with no old frame known.
 */
export function useHeroStateZoom(placeKey: string, stateCode: string | null, reduced: boolean): void {
  // The old map's resting frame (its viewBox), read after every render, since the old map is gone when the place changes.
  const lastFrame = useRef<ViewBox | null>(null)
  const prev = useRef({ key: placeKey, stateCode })
  const seq = useRef(0)
  const flying = useRef<{ svg: SVGSVGElement; cancel: () => void } | null>(null)

  useLayoutEffect(() => {
    if (prev.current.key === placeKey) return
    const was = prev.current
    prev.current = { key: placeKey, stateCode }
    const mine = ++seq.current
    // A flight cut short: start from where its camera is now (a removed svg keeps its last attribute), not where it was going.
    const live = flying.current ? readViewBox(flying.current.svg) : null
    flying.current?.cancel()
    flying.current = null
    document.querySelector(PANEL_MAP)?.removeAttribute(PENDING)
    const from = live ?? lastFrame.current

    const zooms = !was.stateCode !== !stateCode
    if (reduced || !from || !zooms) {
      crossfade()
      // Save the new map's frame once its boxes are all mounted (often after the last render), for the next zoom.
      const t0 = performance.now()
      const record = () => {
        if (mine !== seq.current) return
        const svg = heroSvg(stateCode ? 'state' : 'national')
        const vb = svg ? readViewBox(svg) : null
        if (vb) lastFrame.current = vb
        else if (performance.now() - t0 < WAIT_MS) window.requestAnimationFrame(record)
      }
      window.requestAnimationFrame(record)
      return
    }

    const started = performance.now()
    const step = () => {
      if (mine !== seq.current) return
      const map = document.querySelector<HTMLElement>(PANEL_MAP)
      const svg = heroSvg(stateCode ? 'state' : 'national')
      if (!svg) {
        // Hide the new map while its boxes mount, so the zoom's first frame is the first thing on screen.
        if (performance.now() - started < WAIT_MS) {
          map?.setAttribute(PENDING, '1')
          window.requestAnimationFrame(step)
        } else {
          map?.removeAttribute(PENDING)
          crossfade()
        }
        return
      }
      map?.removeAttribute(PENDING)
      const to = readViewBox(svg)
      if (!to) return
      // The resting frame is where this flight lands; the next change starts from it (no render may follow the landing).
      lastFrame.current = to
      if (to.every((n, i) => Math.abs(n - from[i]!) < 0.5)) return
      flying.current = { svg, cancel: flyViewBox(svg, from) }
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

  useEffect(
    () => () => {
      seq.current++
      flying.current?.cancel()
      document.querySelector(PANEL_MAP)?.removeAttribute(PENDING)
    },
    [],
  )
}

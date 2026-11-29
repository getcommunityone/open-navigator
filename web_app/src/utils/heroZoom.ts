import { interpolateZoom } from 'd3-interpolate'

/**
 * The home hero's state zoom (#1550): the Data Explorer map's camera flight (`CensusDrilldownStage`: d3-zoom with
 * `interpolateZoom`, cubic in-out, 900 ms) on the hero's box maps. The national map and a state's county map share one
 * coordinate space (the us-atlas Albers 975×610 projection), so the flight is the `<svg>`'s `viewBox` moving from the old
 * map's frame to the new one: into a state, the state map starts framed on the whole country (the state small, in its
 * place) and flies in; back to the United States, the national map starts framed on the state and pulls back. The SVG
 * clips to its own box, so nothing spills over the headline, and only one attribute changes per frame.
 */

export type ViewBox = [number, number, number, number]

/** The Data Explorer's zoom into a state is 900 ms (`CensusDrilldownStage`). */
export const HERO_ZOOM_MS = 900

/** d3's default transition ease (`easeCubicInOut`), which the Data Explorer's zoom uses. */
export function easeCubicInOut(t: number): number {
  const u = Math.min(1, Math.max(0, t)) * 2
  const v = u - 2
  return (u <= 1 ? u * u * u : v * v * v + 2) / 2
}

/** Reads an `<svg>`'s `viewBox` attribute, or null when it has none. */
export function readViewBox(svg: Element): ViewBox | null {
  const parts = (svg.getAttribute('viewBox') ?? '').trim().split(/[\s,]+/).map(Number)
  return parts.length === 4 && parts.every(Number.isFinite) && parts[2]! > 0 && parts[3]! > 0 ? (parts as ViewBox) : null
}

/**
 * The camera path from one viewBox to another, as d3's zoom interpolation (van Wijk & Nuij) over each box's centre and
 * size: it pulls back and pushes in along the way, like the Data Explorer. `at(t)` takes the eased progress 0..1.
 */
export function viewBoxPath(from: ViewBox, to: ViewBox): (t: number) => ViewBox {
  // Each view as [centre x, centre y, width]; the height follows from the box's own aspect, blended linearly.
  const z = interpolateZoom([from[0] + from[2] / 2, from[1] + from[3] / 2, from[2]], [to[0] + to[2] / 2, to[1] + to[3] / 2, to[2]])
  const ar0 = from[3] / from[2]
  const ar1 = to[3] / to[2]
  return (t: number) => {
    const [cx, cy, w] = z(t)
    const h = w * (ar0 + (ar1 - ar0) * t)
    return [cx - w / 2, cy - h / 2, w, h]
  }
}

const fmt = (b: ViewBox) => b.map((n) => Math.round(n * 100) / 100).join(' ')

/**
 * Flies `svg`'s viewBox from `from` to its own (final) viewBox over `HERO_ZOOM_MS`. Returns a cancel function, which puts the
 * final viewBox back at once. The final value is read when the flight starts, so a React re-render with the same viewBox
 * (React leaves an unchanged attribute alone) does not fight it.
 */
export function flyViewBox(svg: SVGSVGElement, from: ViewBox): () => void {
  const finalAttr = svg.getAttribute('viewBox')
  const to = readViewBox(svg)
  if (!to || !finalAttr) return () => {}
  const at = viewBoxPath(from, to)
  const start = performance.now()
  let raf = 0
  let done = false
  const finish = () => {
    if (done) return
    done = true
    window.cancelAnimationFrame(raf)
    svg.setAttribute('viewBox', finalAttr)
    svg.removeAttribute('data-hero-zoom')
  }
  const frame = (now: number) => {
    if (done) return
    const t = (now - start) / HERO_ZOOM_MS
    if (t >= 1 || !svg.isConnected) return finish()
    svg.setAttribute('viewBox', fmt(at(easeCubicInOut(t))))
    raf = window.requestAnimationFrame(frame)
  }
  svg.setAttribute('data-hero-zoom', '1')
  svg.setAttribute('viewBox', fmt(at(0)))
  raf = window.requestAnimationFrame(frame)
  return finish
}

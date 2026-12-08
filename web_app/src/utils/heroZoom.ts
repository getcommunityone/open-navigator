/**
 * The map drill zoom (#1550, #1552): one camera move for every map drill, home and story. The national map and a state's
 * county map share one coordinate space (the us-atlas Albers 975×610 projection), so the drill is the `<svg>`'s `viewBox`
 * moving from the old map's frame to the new one. Into a state, the state map starts framed on the whole country (the state
 * small, at its place) and zooms straight in; back out, the national map starts framed on the state and zooms straight out.
 * #2402: the move is one eased van Wijk flight (d3 `interpolateZoom`, the Data Explorer's camera) of about 700 ms, in and
 * out alike. The SVG clips to its own box, and only one attribute changes per frame.
 */

import { interpolateZoom } from 'd3-interpolate'

export type ViewBox = [number, number, number, number]

/**
 * The national -> state flight (#2402, owner: "the animation is much smoother" on the Census county map): about as long as the
 * Data Explorer's flight is smooth, short enough not to drag (#1552 found 900 ms slow).
 */
export const HERO_ZOOM_MS = 700

/** Slow start, slow landing: the whole flight is one eased move. */
export function easeInOutCubic(t: number): number {
  const x = Math.min(1, Math.max(0, t))
  return x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2
}

/**
 * The Data Explorer's camera (#2402): d3-zoom's van Wijk `interpolateZoom` between the two frames' centres and widths, with a
 * mild `rho` so a long flight dips out only a little. The height follows the width's progress, so frames of another shape blend.
 * `at(t)` takes the eased progress 0..1.
 */
export function smoothViewBoxPath(from: ViewBox, to: ViewBox, rho = 1.1): (t: number) => ViewBox {
  const a: [number, number, number] = [from[0] + from[2] / 2, from[1] + from[3] / 2, from[2]]
  const b: [number, number, number] = [to[0] + to[2] / 2, to[1] + to[3] / 2, to[2]]
  const i = (interpolateZoom as unknown as { rho: (r: number) => typeof interpolateZoom }).rho(rho)(a, b)
  const ratio = to[2] / from[2]
  const hRatio = to[3] / from[3]
  return (t: number) => {
    if (t <= 0) return from
    if (t >= 1) return to
    const [cx, cy, w] = i(t)
    // How far the width has come along its own (geometric) path, so the height lands with it.
    const k = Math.abs(ratio - 1) < 1e-6 ? t : Math.log(w / from[2]) / Math.log(ratio)
    const h = from[3] * hRatio ** Math.min(1.5, Math.max(-0.5, k))
    return [cx - w / 2, cy - h / 2, w, h]
  }
}

/** The frame around a bounding box `[x0, y0, x1, y1]`, grown by `pad` of its size each side and never under `minSize` across. */
export function frameOfBounds(b: [number, number, number, number], pad = 0.12, minSize = 40): ViewBox {
  const w = Math.max(minSize, (b[2] - b[0]) * (1 + pad * 2))
  const h = Math.max(minSize, (b[3] - b[1]) * (1 + pad * 2))
  return [(b[0] + b[2]) / 2 - w / 2, (b[1] + b[3]) / 2 - h / 2, w, h]
}

/** Fast start, soft landing. */
export function easeOutCubic(t: number): number {
  const u = 1 - Math.min(1, Math.max(0, t))
  return 1 - u * u * u
}

/** Reads an `<svg>`'s `viewBox` attribute, or null when it has none. */
export function readViewBox(svg: Element): ViewBox | null {
  const parts = (svg.getAttribute('viewBox') ?? '').trim().split(/[\s,]+/).map(Number)
  return parts.length === 4 && parts.every(Number.isFinite) && parts[2]! > 0 && parts[3]! > 0 ? (parts as ViewBox) : null
}

/**
 * A straight camera path from one viewBox to another (#1552: no van Wijk pull-back). The size changes geometrically, so the
 * zoom rate feels even, and the centre moves in step with the size, so the destination grows (or shrinks) in place without
 * swinging across the screen. `at(t)` takes the eased progress 0..1.
 */
export function viewBoxPath(from: ViewBox, to: ViewBox): (t: number) => ViewBox {
  const c0 = [from[0] + from[2] / 2, from[1] + from[3] / 2]
  const c1 = [to[0] + to[2] / 2, to[1] + to[3] / 2]
  const r = to[2] / from[2]
  return (t: number) => {
    const w = from[2] * r ** t
    const h = from[3] * (to[3] / from[3]) ** t
    // How far the size has come, 0..1 (linear in t when the size does not change).
    const k = Math.abs(r - 1) < 1e-6 ? t : (w - from[2]) / (to[2] - from[2])
    const cx = c0[0]! + (c1[0]! - c0[0]!) * k
    const cy = c0[1]! + (c1[1]! - c0[1]!) * k
    return [cx - w / 2, cy - h / 2, w, h]
  }
}

/** A viewBox grown by `factor` around its centre (a short push-in starts from it). */
export function widen(vb: ViewBox, factor: number): ViewBox {
  const w = vb[2] * factor
  const h = vb[3] * factor
  return [vb[0] + vb[2] / 2 - w / 2, vb[1] + vb[3] / 2 - h / 2, w, h]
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
  const at = smoothViewBoxPath(from, to)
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
    svg.setAttribute('viewBox', fmt(at(easeInOutCubic(t))))
    raf = window.requestAnimationFrame(frame)
  }
  svg.setAttribute('data-hero-zoom', '1')
  svg.setAttribute('viewBox', fmt(at(0)))
  raf = window.requestAnimationFrame(frame)
  return finish
}

/** The drill's zoom on the map already on screen (#1552): the same flight as the national -> state one (#2402). */
export const DRILL_ZOOM_MS = HERO_ZOOM_MS

/**
 * The frame around a set of boxes (`<rect>`s, read from their attributes, so no layout is forced), grown by `pad` of its size
 * on each side and never smaller than `minSize` map units across. Null when nothing matches.
 */
export function groupFrame(svg: SVGSVGElement, selector: string, pad = 0.12, minSize = 40): ViewBox | null {
  let x0 = Infinity
  let y0 = Infinity
  let x1 = -Infinity
  let y1 = -Infinity
  for (const el of svg.querySelectorAll(selector)) {
    const x = Number(el.getAttribute('x'))
    const y = Number(el.getAttribute('y'))
    const w = Number(el.getAttribute('width'))
    const h = Number(el.getAttribute('height'))
    if (![x, y, w, h].every(Number.isFinite)) continue
    x0 = Math.min(x0, x)
    y0 = Math.min(y0, y)
    x1 = Math.max(x1, x + w)
    y1 = Math.max(y1, y + h)
  }
  if (!Number.isFinite(x0)) return null
  const cx = (x0 + x1) / 2
  const cy = (y0 + y1) / 2
  const w = Math.max(minSize, (x1 - x0) * (1 + pad * 2))
  const h = Math.max(minSize, (y1 - y0) * (1 + pad * 2))
  return [cx - w / 2, cy - h / 2, w, h]
}

/**
 * Zooms `svg`'s viewBox from where it is now to `to` (#1552), the Data Explorer's motion on the map already on screen, and
 * resolves when it lands, so the caller then switches to the next view. Most switches replace the map. When the same map stays
 * (a town picked on a county map that stays mounted), `restore` puts its own viewBox back, unless something has set a new one
 * since (React re-rendering a changed frame).
 */
export function zoomTo(svg: SVGSVGElement, to: ViewBox, ms = DRILL_ZOOM_MS): Promise<{ restore: () => void }> {
  const own = svg.getAttribute('viewBox')
  const from = readViewBox(svg)
  const landed = fmt(to)
  const restore = () => {
    if (!svg.isConnected) return
    if (own && svg.getAttribute('viewBox') === landed) svg.setAttribute('viewBox', own)
    svg.removeAttribute('data-hero-zoom')
  }
  if (!from || !own) return Promise.resolve({ restore })
  const at = smoothViewBoxPath(from, to)
  const start = performance.now()
  svg.setAttribute('data-hero-zoom', '1')
  return new Promise((resolve) => {
    const frame = (now: number) => {
      const t = (now - start) / ms
      if (t >= 1 || !svg.isConnected) {
        svg.setAttribute('viewBox', landed)
        resolve({ restore })
        return
      }
      svg.setAttribute('viewBox', fmt(at(easeInOutCubic(t))))
      window.requestAnimationFrame(frame)
    }
    window.requestAnimationFrame(frame)
  })
}

/** The whole country's frame on the Albers maps (the national maps' own viewBox, give or take their padding). */
export const COUNTRY_FRAME: ViewBox = [-4, -4, 983, 618]

/** Whether the reader asked for less motion (no drill zoom then). */
export function prefersLessMotion(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** A drill is running: a second click, tap or Enter during its zoom is ignored, so the switch happens once. */
let drilling = false

/** Whether a drill zoom is running (hover re-renders are skipped meanwhile, #2125). */
export function isDrilling(): boolean {
  return drilling
}

/**
 * Zoom `svg` (if any, and motion is welcome) to the frame of the boxes matching `selector`, or to `to`, then run `go` once. A
 * map that is still on the page a moment after the switch gets its own frame back.
 */
export function drillThen(svg: SVGSVGElement | null | undefined, target: { selector: string } | { to: ViewBox }, go: () => void | Promise<unknown>): void {
  if (drilling) return
  const to = svg && !prefersLessMotion() ? ('to' in target ? target.to : groupFrame(svg, target.selector)) : null
  if (!svg || !to) {
    void go()
    return
  }
  drilling = true
  void zoomTo(svg, to).then(({ restore }) => {
    drilling = false
    // `go` may return a promise (a switch that waits for its page, #2125); the map holds its zoomed frame until it settles.
    void Promise.resolve(go()).finally(() =>
      // Two frames: React has committed the switch, so a replaced map is gone and a kept one shows its frame again.
      window.requestAnimationFrame(() => window.requestAnimationFrame(restore)),
    )
  })
}

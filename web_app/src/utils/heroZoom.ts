/**
 * The map drill zoom (#1550, #1552): one camera move for every map drill, home and story. The national map and a state's
 * county map share one coordinate space (the us-atlas Albers 975×610 projection), so the drill is the `<svg>`'s `viewBox`
 * moving from the old map's frame to the new one. Into a state, the state map starts framed on the whole country (the state
 * small, at its place) and zooms straight in; back out, the national map starts framed on the state and zooms straight out.
 * The move is straight (no pull-back) and quick, with a fast start and a soft landing. The SVG clips to its own box, and
 * only one attribute changes per frame.
 */

export type ViewBox = [number, number, number, number]

/** Quick enough to feel instant, long enough to read as a zoom (#1552; the owner found 900 ms slow). */
export const HERO_ZOOM_MS = 450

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
    svg.setAttribute('viewBox', fmt(at(easeOutCubic(t))))
    raf = window.requestAnimationFrame(frame)
  }
  svg.setAttribute('data-hero-zoom', '1')
  svg.setAttribute('viewBox', fmt(at(0)))
  raf = window.requestAnimationFrame(frame)
  return finish
}

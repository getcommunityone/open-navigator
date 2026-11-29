import { useLayoutEffect, useRef } from 'react'
import { flyViewBox, readViewBox, widen, type ViewBox } from '../../utils/heroZoom'

/** How long a zoom waits for the new map to draw (its counts and shapes may still be loading; the skeleton shows meanwhile)
 * before it gives up and just shows it. */
const WAIT_MS = 15000
const PENDING = 'data-hero-zoom-pending'
/** A drill from a state into one of its towns lands on the same state frame, so it starts this much wider: a short push-in. */
const PUSH_IN = 1.35
/** A map that mounts within this long of another map leaving (a page remount, the story opened from the home map) drills from it. */
const HANDOFF_MS = 15000

/**
 * The last map shown, across every map on every page (#1552): the story Overview remounts its screen on each place change, and
 * the home map hands over to the story's map when it opens a story, so a new map starts its zoom from the frame the reader
 * last saw. `leftAt` is when that map unmounted (Infinity while it is still on screen).
 */
let lastShown: { frame: ViewBox; key: string; stateCode: string | null; leftAt: number } | null = null

const NATIONAL_SVG = 'svg[data-national-grid][data-grid-complete], svg[data-map="national"][data-grid-complete]'
const STATE_SVG = 'svg[data-map="county"][data-grid-complete], svg[data-zoom][data-grid-complete]'

/**
 * The map's drawn `<svg>` with every box mounted (`data-grid-complete`): a national map, or a state's county map or outline.
 * A map still mounting its boxes is not returned, so a zoom never plays against a half-drawn grid.
 */
function mapSvg(container: Element | null, want: 'national' | 'state' | 'any'): SVGSVGElement | null {
  if (!container) return null
  const svg = container.querySelector<SVGSVGElement>(want === 'national' ? NATIONAL_SVG : want === 'state' ? STATE_SVG : `${NATIONAL_SVG}, ${STATE_SVG}`)
  if (!svg) return null
  const r = svg.getBoundingClientRect()
  return r.width > 0 && r.height > 0 ? svg : null
}

interface Options {
  /** Changes whenever the place shown changes (state and city). */
  placeKey: string
  /** The state shown, or null for the country. */
  stateCode: string | null
  reduced: boolean
  /** Crossfade the container (`data-xfade`) on a change that does not zoom (the home hero). */
  crossfade?: boolean
}

/**
 * The one map drill (#1550, #1552), shared by the home hero and the story Overview: a straight, quick `viewBox` zoom.
 * Country -> state zooms in, state -> country zooms out, state -> one of its towns pushes in; another change (state -> state)
 * crossfades when asked. A map that mounts right after another left (the story remounting, or opened from the home map)
 * zooms from that map's last frame. The maps share the Albers coordinate space, so the new map's viewBox starts at the old
 * map's frame. Under reduced motion nothing zooms.
 */
export function useMapZoom(getContainer: () => Element | null, { placeKey, stateCode, reduced, crossfade = false }: Options): void {
  // The old map's resting frame (its viewBox), read after every render, since the old map is gone when the place changes.
  const lastFrame = useRef<ViewBox | null>(null)
  const prev = useRef<{ key: string; stateCode: string | null } | null>(null)
  const seq = useRef(0)
  const flying = useRef<{ svg: SVGSVGElement; cancel: () => void } | null>(null)
  const latest = useRef({ getContainer })
  latest.current = { getContainer }

  // A first mount with nothing to drill from: just note the map's frame once it is drawn.
  const record0 = () => {
    const t0 = performance.now()
    const mine = seq.current
    const tick = () => {
      if (mine !== seq.current) return
      const svg = mapSvg(latest.current.getContainer(), 'any')
      const vb = svg ? readViewBox(svg) : null
      if (vb) {
        lastFrame.current = vb
        lastShown = { frame: vb, key: prev.current!.key, stateCode: prev.current!.stateCode, leftAt: Infinity }
      } else if (performance.now() - t0 < WAIT_MS) window.requestAnimationFrame(tick)
    }
    tick()
  }

  useLayoutEffect(() => {
    // First mount: drill from the map the reader just left, if it left a moment ago (a remount, or a story opened from home).
    const handoff = !prev.current && lastShown && performance.now() - lastShown.leftAt < HANDOFF_MS ? lastShown : null
    const was = prev.current ?? (handoff ? { key: handoff.key, stateCode: handoff.stateCode } : null)
    if (handoff && !lastFrame.current) lastFrame.current = handoff.frame
    prev.current = { key: placeKey, stateCode }
    if (!was || was.key === placeKey) {
      // Nothing to zoom: note the map's frame once it is drawn (it often finishes after the last render).
      if (!lastFrame.current || !was) record0()
      return
    }
    const container = latest.current.getContainer()
    const mine = ++seq.current
    // A zoom cut short: start from where its camera is now (a removed svg keeps its last attribute), not where it was going.
    const live = flying.current ? readViewBox(flying.current.svg) : null
    flying.current?.cancel()
    flying.current = null
    container?.removeAttribute(PENDING)

    const fade = () => {
      if (!crossfade || !(container instanceof HTMLElement)) return
      container.removeAttribute('data-xfade')
      void container.offsetWidth
      container.setAttribute('data-xfade', '1')
    }
    const want = stateCode ? 'state' : 'national'
    // Save the new map's frame once its boxes are all mounted (often after the last render), for the next zoom.
    const record = (t0: number) => {
      if (mine !== seq.current) return
      const svg = mapSvg(latest.current.getContainer(), want)
      const vb = svg ? readViewBox(svg) : null
      if (vb) {
        lastFrame.current = vb
        lastShown = { frame: vb, key: placeKey, stateCode, leftAt: Infinity }
      } else if (performance.now() - t0 < WAIT_MS) window.requestAnimationFrame(() => record(t0))
    }

    const cityOf = (k: string) => k.split('|')[1] ?? ''
    // Down from a state into one of its towns: the same state frame, so a short push-in.
    const townDrill = Boolean(stateCode) && was.stateCode === stateCode && !cityOf(was.key) && Boolean(cityOf(placeKey))
    const zooms = !was.stateCode !== !stateCode
    const from: ViewBox | 'push' | null = townDrill ? 'push' : (live ?? lastFrame.current)
    if (reduced || !from || !(zooms || townDrill)) {
      fade()
      record(performance.now())
      return
    }

    const started = performance.now()
    const step = () => {
      if (mine !== seq.current) return
      const box = latest.current.getContainer()
      // This map has left the page (a remount): the map that replaced it runs its own zoom.
      if (!box) return
      const svg = mapSvg(box, want)
      if (!svg) {
        // Hide the new map while its boxes mount, so the zoom's first frame is the first thing on screen.
        if (performance.now() - started < WAIT_MS) {
          box?.setAttribute(PENDING, '1')
          window.requestAnimationFrame(step)
        } else {
          box?.removeAttribute(PENDING)
          fade()
        }
        return
      }
      box?.removeAttribute(PENDING)
      const to = readViewBox(svg)
      if (!to) return
      // The resting frame is where this zoom lands; the next change starts from it (no render may follow the landing).
      lastFrame.current = to
      lastShown = { frame: to, key: placeKey, stateCode, leftAt: Infinity }
      const start = from === 'push' ? widen(to, PUSH_IN) : from
      if (to.every((n, i) => Math.abs(n - start[i]!) < 0.5)) return
      flying.current = { svg, cancel: flyViewBox(svg, start) }
    }
    // Check this frame first (the new map may already be drawn), so the zoom's first frame is set before it paints.
    step()
    // record0 and getContainer are read through refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [placeKey, stateCode, reduced, crossfade])

  // Remember the map's frame after every render. Declared after the zoom so that, in the commit that changes the place,
  // the zoom reads the old map's frame before this overwrites it with the new one. A frame mid-zoom is not a resting one.
  useLayoutEffect(() => {
    const svg = mapSvg(latest.current.getContainer(), 'any')
    if (!svg || svg.hasAttribute('data-hero-zoom')) return
    const vb = readViewBox(svg)
    if (vb && prev.current) {
      lastFrame.current = vb
      lastShown = { frame: vb, key: prev.current.key, stateCode: prev.current.stateCode, leftAt: Infinity }
    }
  })

  // A layout cleanup, so it runs before the next map's layout effect in the same commit (a remount) and that map sees the handoff.
  // It cancels nothing: a zoom stops itself when its map leaves the page, and React's development double-mount (which runs
  // this cleanup and then the effect again on the same map) must not kill a zoom that has just started.
  useLayoutEffect(
    () => () => {
      // This map is leaving: a map mounting within HANDOFF_MS drills from the frame it was resting on.
      if (lastShown) lastShown = { ...lastShown, leftAt: performance.now() }
    },
    [],
  )
}


import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ComponentProps, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import StoryStatesMap from './StoryStatesMap'
import HomeShapeMap, { warmStateMap } from './HomeShapeMap'
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion'
import { enterState, initialLayer, leaveState, type HomeMapLayer } from './homeMapHandoff'

/** How long the squares and the state's shapes cross-fade. The camera's own flight (`HERO_ZOOM_MS`) runs alongside. */
export const GHOST_FADE_MS = 240

export type SquaresProps = Omit<ComponentProps<typeof StoryStatesMap>, 'onMapState' | 'plainDrill' | 'onStateHover'>
export type ShapeProps = Omit<ComponentProps<typeof HomeShapeMap>, 'mapState' | 'onMapState' | 'flyIn' | 'onSettled' | 'topicId'>

interface Props {
  topicId: number
  /** The state the map is drilled into (the URL's `map_state`, else the story's state), or null for the country. */
  mapState: string | null
  /** A state was picked (a code) or the way back was taken (null). The caller writes it to the URL. */
  onMapState: (stateCode: string | null) => void
  /** The Back bar's row. Always reserved, so a drill never moves the map. */
  bar: ReactNode
  /** The national level: the square map, as it was before the shape map (#2431). */
  squares: SquaresProps
  /** The state level: counties as shapes (#2420), flown into from the squares. */
  shape: ShapeProps
}

interface Box {
  left: number
  top: number
  width: number
}

interface Ghost {
  node: SVGSVGElement
  /** Null until the new map's frame is measured (the cross-fade into the shapes). */
  box: Box | null
  /** The fade starts when the map under it is ready. */
  go: boolean
}

/** A frozen copy of a map's `<svg>` that is only looked at: no handlers, no focus, none of the attributes the page's checks look for. */
function frozenCopy(svg: SVGSVGElement): SVGSVGElement {
  const c = svg.cloneNode(true) as SVGSVGElement
  for (const a of ['data-map', 'data-national-grid', 'data-zoom', 'data-grid-complete', 'tabindex', 'role', 'aria-label', 'aria-activedescendant', 'aria-describedby']) c.removeAttribute(a)
  c.querySelectorAll('[data-hover-drill-cue]').forEach((e) => e.remove())
  c.setAttribute('aria-hidden', 'true')
  c.setAttribute('focusable', 'false')
  c.querySelectorAll('[data-state],[data-box],[data-group],[tabindex],title').forEach((e) => {
    if (e.tagName.toLowerCase() === 'title') e.remove()
    else for (const a of ['data-state', 'data-box', 'data-group', 'tabindex']) e.removeAttribute(a)
  })
  c.style.width = '100%'
  c.style.height = 'auto'
  c.style.maxHeight = 'none'
  c.style.visibility = 'visible'
  return c
}

const relBox = (el: Element, within: Element): Box => {
  const a = el.getBoundingClientRect()
  const b = within.getBoundingClientRect()
  return { left: a.left - b.left, top: a.top - b.top, width: a.width }
}

function GhostView({ ghost, onDone }: { ghost: Ghost; onDone: () => void }) {
  const [off, setOff] = useState(false)
  useEffect(() => {
    if (!ghost.go) return
    const r = window.requestAnimationFrame(() => window.requestAnimationFrame(() => setOff(true)))
    const t = window.setTimeout(onDone, GHOST_FADE_MS + 120)
    return () => {
      window.cancelAnimationFrame(r)
      window.clearTimeout(t)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ghost.go, ghost.node])
  if (!ghost.box) return null
  return (
    <div
      aria-hidden="true"
      data-map-ghost=""
      ref={(el) => {
        if (el && el.firstChild !== ghost.node) el.replaceChildren(ghost.node)
      }}
      style={{ position: 'absolute', left: ghost.box.left, top: ghost.box.top, width: ghost.box.width, pointerEvents: 'none', zIndex: 5, opacity: off ? 0 : 1, transition: `opacity ${GHOST_FADE_MS}ms ease` }}
    />
  )
}

/**
 * #2431: where a home topic card's map goes from the country to a state, in one place for every card. The country is the
 * square map (`StoryStatesMap`). A state is the shape map (`HomeShapeMap`, #2420): the squares are cross-faded into the
 * country's shapes where they stand (the squares are never scaled up) and the camera flies into the state's counties; back
 * flies out, then the shapes give way to the squares. A reader who asked for less motion gets the jump.
 */
export default function HomeStoryMap({ topicId, mapState, onMapState, bar, squares, shape }: Props) {
  const qc = useQueryClient()
  const reduced = usePrefersReducedMotion()
  const wrapRef = useRef<HTMLDivElement>(null)
  const [layer, setLayer] = useState<HomeMapLayer>(initialLayer(mapState))
  const [ghost, setGhost] = useState<Ghost | null>(null)
  const [flyIn, setFlyIn] = useState(false)
  // #1458: once the country squares have been drawn, keep them mounted (parked) through a drill so Back does not remount them.
  const [keepSquares, setKeepSquares] = useState(!mapState)
  const refocus = useRef(false)
  const live = useRef({ mapState, layer, reduced })
  live.current = { mapState, layer, reduced }
  useEffect(() => {
    if (!mapState) setKeepSquares(true)
  }, [mapState])

  const shapeSvg = () => wrapRef.current?.querySelector<SVGSVGElement>('[data-shape-map] svg[data-map]') ?? null
  const squaresSvg = () => wrapRef.current?.querySelector<SVGSVGElement>('svg[data-national-grid]') ?? null

  // Into a state: the squares are still on screen in this commit. Copy them, then hand over to the shapes.
  useLayoutEffect(() => {
    const wrap = wrapRef.current
    const svg = squaresSvg()
    const step = enterState({ layer, mapState, reduced, hasSvg: Boolean(svg) })
    if (!step) return
    refocus.current = Boolean(wrap && document.activeElement && wrap.contains(document.activeElement) && document.activeElement !== document.body)
    if (svg && step.ghost) setGhost({ node: frozenCopy(svg), box: null, go: true })
    setFlyIn(step.flyIn)
    setLayer(step.layer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapState, layer])

  // The shapes are mounted: put the squares' copy exactly over the shape map's frame; or move focus along.
  useLayoutEffect(() => {
    const wrap = wrapRef.current
    if (layer !== 'shapes' || !wrap) return
    if (ghost && !ghost.box && ghost.go) {
      const svg = shapeSvg()
      if (svg) setGhost({ ...ghost, box: relBox(svg, wrap) })
      else setGhost(null)
    }
    if (refocus.current && mapState) {
      const svg = shapeSvg()
      if (svg) {
        svg.focus({ preventScroll: true })
        refocus.current = false
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layer, ghost, mapState])

  // Out of a state: the camera flies back; when it lands, the shapes are copied over the squares and fade away.
  const toSquares = useCallback(() => {
    const { mapState: ms, layer: l, reduced: r } = live.current
    const wrap = wrapRef.current
    const svg = shapeSvg()
    const step = leaveState({ layer: l, mapState: ms, reduced: r, hasSvg: Boolean(svg), landed: true })
    if (!step || !wrap) return
    refocus.current = Boolean(document.activeElement && wrap.contains(document.activeElement) && document.activeElement !== document.body)
    if (svg && step.ghost) setGhost({ node: frozenCopy(svg), box: relBox(svg, wrap), go: false })
    setLayer(step.layer)
  }, [])

  // Out, but nothing flies (the map was showing a layer without the camera, or is not drawn yet): swap at once.
  useLayoutEffect(() => {
    if (leaveState({ layer, mapState, reduced, hasSvg: Boolean(shapeSvg()), landed: false })) toSquares()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapState, layer])

  // The squares under the copy are drawn: start the fade, over their own frame.
  useEffect(() => {
    if (layer !== 'squares' || !ghost || ghost.go) return
    let raf = 0
    const t0 = performance.now()
    const wait = () => {
      const wrap = wrapRef.current
      const svg = wrap?.querySelector<SVGSVGElement>('svg[data-national-grid="ready"]')
      if (wrap && svg) {
        setGhost((g) => (g ? { ...g, box: relBox(svg, wrap), go: true } : g))
        if (refocus.current) {
          svg.focus({ preventScroll: true })
          refocus.current = false
        }
      } else if (performance.now() - t0 > 1500) setGhost(null)
      else raf = window.requestAnimationFrame(wait)
    }
    raf = window.requestAnimationFrame(wait)
    return () => window.cancelAnimationFrame(raf)
  }, [layer, ghost])

  // Hover or tap on a state warms its counties and places, so the drill shows no skeleton.
  const lastWarm = useRef<string | null>(null)
  const warm = (code: string) => {
    if (lastWarm.current === code) return
    lastWarm.current = code
    warmStateMap(qc, { topicId, side: shape.side, proposition: shape.proposition }, code)
  }

  // #2946: the map's header row (figures and controls) sticks right under the Back bar, so it needs the bar's real
  // height (it wraps on a phone); measured, not a guessed rem.
  const barRef = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const bar = barRef.current
    const wrap = wrapRef.current
    if (!bar || !wrap) return
    const set = () => wrap.style.setProperty('--home-map-bar-h', `${mapState ? bar.offsetHeight : 0}px`)
    set()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(set)
    ro.observe(bar)
    return () => ro.disconnect()
  }, [mapState])

  return (
    <div ref={wrapRef} style={{ position: 'relative', scrollMarginTop: 'var(--site-header-h, 0px)' }} data-home-map={layer}>
      {/* One continuous map (#2420): the bar's row is always reserved, so drilling never moves the map. */}
      {/* #2451 (owner: "Back button is hidden out of view"): the bar sticks under the site header while the map is in view. */}
      <div ref={barRef} className={`home-map-bar md:min-h-[2.6rem]${mapState ? ' min-h-[2.9rem]' : ''}`} data-sticky-bar={mapState ? '' : undefined}>{mapState && bar}</div>
      {(layer === 'squares' || keepSquares) && (
        <StoryStatesMap
          {...squares}
          parked={layer !== 'squares'}
          plainDrill
          phoneTitleHidden
          onMapState={(code) => onMapState(code)}
          onStateHover={warm}
          onDrillStart={(code) => {
            warm(code)
            squares.onDrillStart?.(code)
          }}
        />
      )}
      {layer !== 'squares' && (
        <HomeShapeMap {...shape} topicId={topicId} mapState={mapState} onMapState={onMapState} flyIn={flyIn} onSettled={toSquares} />
      )}
      {ghost && <GhostView ghost={ghost} onDone={() => setGhost(null)} />}
    </div>
  )
}

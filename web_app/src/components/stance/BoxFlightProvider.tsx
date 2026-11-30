import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import usePrefersReducedMotion from '../../hooks/usePrefersReducedMotion'
import {
  captureDomBoxes,
  eligibleFlightTiles,
  planCrossFlight,
  retargetPlan,
  sampleCrossFlight,
  LANDING_FADE_MS,
  MAX_PARTICLES,
  MAX_MEASURED,
  type CrossFlightPlan,
  type ParticleBox,
} from './boxFlightBridge'

export interface LaunchFlightOptions {
  /** DOM subtree whose `[data-box]` elements start the flight (ignored when `boxes` is given). */
  source?: Element | null
  /** Pre-captured starting boxes in viewport space. */
  boxes?: ParticleBox[]
  /** Group key (`data-state` or `data-group`) to lift & fly while others scatter and dissolve. */
  focusGroup?: string | null
  /** CSS selector for the destination container whose `[data-box]` marks receive the particles. */
  targetSelector: string
}

interface FlightJob {
  id: number
  from: ParticleBox[]
  focusGroup: string | null
  targetSelector: string
  /** Reduced motion: no flight, the target's boxes fade in. */
  reduced: boolean
}

export interface BoxFlightApi {
  /** Start a cross-page or cross-screen particle flight toward `targetSelector`. */
  launch: (opts: LaunchFlightOptions) => void
  cancel: () => void
  /** True while a flight is waiting for its target or animating across the viewport. */
  isFlying: boolean
}

const NOOP_API: BoxFlightApi = {
  launch: () => {},
  cancel: () => {},
  isFlying: false,
}

const BoxFlightContext = createContext<BoxFlightApi>(NOOP_API)

export function useBoxFlight(): BoxFlightApi {
  return useContext(BoxFlightContext)
}

function dividerBottom(): number {
  const top = document.querySelector('.stance-story .stance-top')
  return top ? Math.max(0, top.getBoundingClientRect().bottom) : 0
}

const WAIT_TARGET_MS = 5000
/** The target must hold still this long (layout, scroll, fonts) before the flight is planned toward it (#1485). */
const SETTLE_MS = 110
/** A target that never holds still is flown to after this long: the landing then follows the live boxes (retargetPlan). */
const SETTLE_GIVE_UP_MS = 1700
/** Reduced motion: the old boxes are not drawn; the new ones fade in (ms). */
const REDUCED_FADE_MS = 160

/** A cheap fingerprint of a target's layout: box count, a spread of box rects, the scroll position and the font state. */
function layoutSignature(target: Element): string {
  const all = target.querySelectorAll('[data-box]')
  const n = all.length
  const parts: string[] = [String(n), String(Math.round(window.scrollY)), document.fonts?.status ?? '']
  const k = Math.min(n, 28)
  for (let i = 0; i < k; i++) {
    const r = all[k === 1 ? 0 : Math.floor((i * (n - 1)) / (k - 1))]!.getBoundingClientRect()
    parts.push(`${Math.round(r.left * 4)},${Math.round(r.top * 4)},${Math.round(r.width * 4)}`)
  }
  return parts.join('|')
}

/** Test hook: with `window.__boxFlightProbe = true` each flight leaves its final canvas poses for e2e/box-flight-landing. */
interface FlightProbe {
  target: string
  poses: Array<{ x: number; y: number; w: number; h: number; el: Element | null; kind: string }>
  at: number
}
/** A target that exists but has drawn no boxes after this long has none (#1415). */
const TARGET_EMPTY_MS = 500

function drawRoundedBox(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  rx: number,
): void {
  const r = Math.min(rx, w / 2, h / 2)
  if (typeof ctx.roundRect === 'function') {
    ctx.beginPath()
    ctx.roundRect(x, y, w, h, r)
    ctx.fill()
    return
  }
  ctx.fillRect(x, y, w, h)
}

function clearHiddenMarks(): void {
  if (typeof document === 'undefined') return
  document.querySelectorAll('[data-box-flight-hide]').forEach((el) => el.removeAttribute('data-box-flight-hide'))
  document.querySelectorAll('[data-box-flight-reveal]').forEach((el) => el.removeAttribute('data-box-flight-reveal'))
}

/** Resolve comma-separated selectors in priority order (unlike `querySelector`, which returns first in DOM order). */
function resolveTarget(selectorList: string): Element | null {
  for (const raw of selectorList.split(',')) {
    const sel = raw.trim()
    if (!sel) continue
    const el = document.querySelector(sel)
    if (el) return el
  }
  return null
}

/**
 * Viewport-level particle stage (#1400): renders flying `[data-box]` squares across route changes (`/` ↔ `/stories/:id`)
 * and across story screens (`useStoryBoxTransition`). Under `prefers-reduced-motion: reduce`, launches are no-ops.
 */
export function BoxFlightProvider({ children }: { children: ReactNode }) {
  const reduced = usePrefersReducedMotion()
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [job, setJob] = useState<FlightJob | null>(null)
  const seqRef = useRef(1)
  const launch = useCallback(
    (opts: LaunchFlightOptions) => {
      if (typeof document === 'undefined') return
      const source = opts.source?.querySelector('[data-panel][data-live]') ?? opts.source
      const from = eligibleFlightTiles(opts.boxes ?? captureDomBoxes(source, MAX_MEASURED, false, true), dividerBottom())
      if (!from.length) {
        setJob(null)
        return
      }
      setJob({
        id: seqRef.current++,
        from,
        focusGroup: opts.focusGroup ?? null,
        targetSelector: opts.targetSelector,
        reduced,
      })
    },
    [reduced],
  )

  const cancel = useCallback(() => {
    clearHiddenMarks()
    setJob(null)
  }, [])

  useEffect(() => {
    if (!job) return
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d') ?? null
    if (!job.reduced && (!canvas || !ctx)) {
      clearHiddenMarks()
      setJob(null)
      return
    }

    let dead = false
    let raf = 0
    let plan: CrossFlightPlan | null = null
    let startedAt = 0
    let hiddenTarget: Element | null = null
    let sig = -1
    let stableSince = 0
    // After the flight has landed: the canvas fades out while the DOM boxes fade in, on the same rects.
    let fadeAt = 0
    let landedSig = ''
    const t0 = performance.now()

    const syncSize = () => {
      if (!canvas || !ctx) return
      const dpr = window.devicePixelRatio || 1
      const w = window.innerWidth
      const h = window.innerHeight
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
        canvas.width = Math.round(w * dpr)
        canvas.height = Math.round(h * dpr)
        canvas.style.width = `${w}px`
        canvas.style.height = `${h}px`
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)
    }

    const renderFrames = (
      frames: Array<{
        x: number
        y: number
        w: number
        h: number
        rx: number
        color: string
        opacity: number
        angle?: number
        lifted?: number
      }>,
      alpha = 1,
    ) => {
      if (!ctx) return
      syncSize()
      const top = dividerBottom()
      const width = window.innerWidth
      const height = window.innerHeight
      ctx.save()
      ctx.beginPath()
      ctx.rect(0, top, width, Math.max(0, height - top))
      ctx.clip()
      const active = hiddenTarget?.closest('[data-panel]') ?? resolveTarget(job.targetSelector)?.closest('[data-panel]')
      active?.querySelectorAll('.stance-head, .stance-card').forEach((copy) => {
        const rect = copy.getBoundingClientRect()
        if (!rect.width || !rect.height) return
        ctx.beginPath()
        ctx.rect(0, 0, width, height)
        ctx.rect(rect.left, rect.top, rect.width, rect.height)
        ctx.clip('evenodd')
      })
      for (let i = frames.length - 1; i >= 0; i--) {
        const f = frames[i]!
        const o = f.opacity * alpha
        if (o <= 0.01 || f.w <= 0.4 || f.h <= 0.4) continue
        ctx.save()
        ctx.translate(f.x, f.y)
        if (f.angle) ctx.rotate(f.angle)
        if (f.lifted && f.lifted > 0.02) {
          ctx.globalAlpha = 0.2 * f.lifted * o
          ctx.fillStyle = '#1c1917'
          drawRoundedBox(ctx, -f.w / 2 + 1.5, -f.h / 2 + 3.5, f.w * 1.04, f.h * 1.04, f.rx)
        }
        ctx.globalAlpha = Math.min(1, Math.max(0, o))
        ctx.fillStyle = f.color
        drawRoundedBox(ctx, -f.w / 2, -f.h / 2, f.w, f.h, f.rx)
        ctx.restore()
      }
      ctx.restore()
    }

    const finish = () => {
      if (dead) return
      dead = true
      cancelAnimationFrame(raf)
      if (hiddenTarget) hiddenTarget.removeAttribute('data-box-flight-hide')
      clearHiddenMarks()
      setJob(null)
    }

    /** Hand over to the DOM boxes: they fade 0 -> 1 where the canvas boxes stand (a transition on the reveal attribute). */
    const reveal = (now: number, ms: number) => {
      fadeAt = now
      if (hiddenTarget) {
        hiddenTarget.setAttribute('data-box-flight-reveal', '1')
        ;(hiddenTarget as HTMLElement).style.setProperty('--box-flight-reveal-ms', `${ms}ms`)
        hiddenTarget.removeAttribute('data-box-flight-hide')
      }
    }

    const onInterrupt = () => {
      if (performance.now() - t0 < 90) return
      finish()
    }

    const tick = (now: number) => {
      if (dead) return
      if (fadeAt) {
        const ms = job.reduced ? REDUCED_FADE_MS : LANDING_FADE_MS
        const k = (now - fadeAt) / ms
        if (k >= 1) {
          finish()
          return
        }
        if (plan) {
          retargetPlan(plan)
          renderFrames(sampleCrossFlight(plan, plan.total), 1 - k)
        }
        raf = requestAnimationFrame(tick)
        return
      }
      if (!plan) {
        if (now - t0 > WAIT_TARGET_MS) {
          finish()
          return
        }
        const target = resolveTarget(job.targetSelector)
        const count = target ? target.querySelectorAll('[data-box]').length : 0
        // Give a loading chart time to mount its tiles before counting them.
        const stillLoading = !!target?.querySelector('.map-skeleton')
        if (target && count === 0 && !stillLoading && now - t0 > TARGET_EMPTY_MS) {
          finish()
          return
        }
        // Settled: the box count has held for SETTLE_MS. Rects keep moving while the headline and the fit land; waiting
        // on those held the old boxes still for the whole give-up, then the move was skipped (#1511). The flight retargets
        // onto the live rects each frame, so it can start once every box is mounted.
        let settled = false
        if (target && count > 0) {
          if (count !== sig) {
            sig = count
            stableSince = now
          }
          settled = now - stableSince >= SETTLE_MS
          if (!settled && now - t0 > SETTLE_GIVE_UP_MS) settled = true
        }
        const to = settled && target ? eligibleFlightTiles(captureDomBoxes(target, MAX_PARTICLES, true, true), dividerBottom()) : []
        if (settled && !to.length && !stillLoading && now - t0 > TARGET_EMPTY_MS) {
          finish()
          return
        }
        if (target && to.length) {
          hiddenTarget = target
          target.setAttribute('data-box-flight-hide', '1')
          if (job.reduced) {
            reveal(now, REDUCED_FADE_MS)
            raf = requestAnimationFrame(tick)
            return
          }
          plan = planCrossFlight(job.from, to, { focusGroup: job.focusGroup })
          // `now` is this frame's timestamp, taken before the measure and the plan. Those can block for seconds on a
          // full map. Starting the clock from that stale timestamp made the next frame already past the end, so the
          // boxes never travelled: they jumped to the landing (#1511).
          const plannedAt = performance.now()
          startedAt = job.focusGroup ? plannedAt - Math.min(plan.lift, Math.max(0, plannedAt - t0)) : plannedAt
        } else {
          raf = requestAnimationFrame(tick)
          return
        }
      }
      if (!plan) {
        raf = requestAnimationFrame(tick)
        return
      }

      const elapsed = Math.max(0, performance.now() - startedAt)
      // Landing poses follow the live DOM boxes. A full map is thousands of rects, so re-read them when the layout
      // fingerprint changes, and always on the frame the flight lands. (Named apart from the settle fingerprint above:
      // a const with the same name shadows it for this whole function and throws before the first frame.)
      const layoutSig = hiddenTarget ? layoutSignature(hiddenTarget) : ''
      if (layoutSig !== landedSig || elapsed >= plan.total) {
        landedSig = layoutSig
        retargetPlan(plan)
      }
      if (elapsed >= plan.total) {
        const probe = (window as unknown as { __boxFlightProbe?: boolean }).__boxFlightProbe
        const final = sampleCrossFlight(plan, plan.total)
        if (probe) {
          const rec: FlightProbe = {
            target: job.targetSelector,
            at: performance.now(),
            poses: final.map((f, i) => ({ x: f.x, y: f.y, w: f.w, h: f.h, el: plan!.steps[i]!.toEl ?? null, kind: plan!.steps[i]!.kind })),
          }
          ;(window as unknown as { __boxFlightLast?: FlightProbe }).__boxFlightLast = rec
        }
        renderFrames(final)
        reveal(now, LANDING_FADE_MS)
        raf = requestAnimationFrame(tick)
        return
      }
      renderFrames(sampleCrossFlight(plan, elapsed))
      raf = requestAnimationFrame(tick)
    }

    raf = requestAnimationFrame(tick)
    window.addEventListener('pointerdown', onInterrupt, true)
    window.addEventListener('keydown', onInterrupt, true)
    window.addEventListener('touchstart', onInterrupt, true)

    return () => {
      dead = true
      cancelAnimationFrame(raf)
      if (hiddenTarget) hiddenTarget.removeAttribute('data-box-flight-hide')
      clearHiddenMarks()
      window.removeEventListener('pointerdown', onInterrupt, true)
      window.removeEventListener('keydown', onInterrupt, true)
      window.removeEventListener('touchstart', onInterrupt, true)
    }
  }, [job])

  // The API never changes identity while a flight starts and ends (#1411): every story panel and map reads it from context, and a
  // new value redrew them all (the county map's thousands of boxes included) twice per screen change. `isFlying` is read on
  // demand from a ref.
  const flyingRef = useRef(false)
  flyingRef.current = job != null
  const value = useMemo<BoxFlightApi>(
    () => ({
      launch,
      cancel,
      get isFlying() {
        return flyingRef.current
      },
    }),
    [launch, cancel],
  )

  return (
    <BoxFlightContext.Provider value={value}>
      {children}
      {job && !job.reduced && <canvas ref={canvasRef} className="box-flight-canvas" aria-hidden="true" />}
    </BoxFlightContext.Provider>
  )
}

import { useCallback, useEffect, useMemo, useRef, type RefObject } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'

/** Pinned scroll distance per screen, as a share of the frame height (the brief: roughly 220 to 320 %). */
const DIST = 2.8
/** Where the beats sit on a round's 0..1 timeline. */
export const QUESTION_HOLD = 0.62
export const REVEAL_HOLD = 0.9

export type HoldKind = 'q' | 'r' | 'cover'
export type ChallengeStop = 'finding' | 'question' | 'reveal'
export interface Hold {
  pos: number
  /** 0-based screen, or `count` for the untimed end screen. */
  round: number
  kind: HoldKind | 'end'
  /** Challenge three-stop rhythm (#969); absent on story screens. */
  stop?: ChallengeStop
}

/**
 * How the screens move (#915).
 * `pinned`: a wide screen with motion allowed. Every screen is pinned and scrubbed by the scroll (GSAP ScrollTrigger + Lenis).
 * `snap`: a phone with motion allowed. Full-height screens, native scrolling with CSS scroll snap (one screen per swipe), and
 * each screen's content animates in as it arrives and out as it leaves.
 * `stacked`: reduced motion. Plain panels, native scrolling, nothing moves.
 */
export type ActsMode = 'pinned' | 'snap' | 'stacked'

/** Which mode a page gets. Reduced motion always wins. */
export function actsMode(reducedMotion: boolean, wide: boolean): ActsMode {
  if (reducedMotion) return 'stacked'
  return wide ? 'pinned' : 'snap'
}

/**
 * The React key of a story's list of screens (#1731). The pinned layout moves each screen into a wrapper of its own, so
 * when the set of screens changes React can't take one out: the list is rebuilt whole, keyed by the screens in it. The
 * other layouts leave the screens where React put them, so the list keeps one key and a dropped screen is just removed;
 * the screens that stay are not built again.
 */
export function actsKey(mode: ActsMode, screensKey: string): string {
  return mode === 'pinned' ? screensKey : mode
}

/** The class on `<html>` that turns scroll snap on for the page (see stance.css). Removed when the page unmounts. */
const SNAP_CLASS = 'stance-snap'

/**
 * Marks each screen with where it is: `data-state="in"` when it fills the frame, `above` or `below` otherwise, and
 * `data-leaving` once it has started to go. stance.css moves the content between those states, so a screen's title and blocks
 * rise in when it arrives, fade as it leaves, and play again on every return.
 */
function paintStates(game: HTMLElement, screens: HTMLElement[]): void {
  const off = frameOffset(game)
  const vh = window.innerHeight
  for (const el of screens) {
    const r = el.getBoundingClientRect()
    const frame = Math.max(1, Math.min(r.height, vh - off))
    const vis = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, off)) / frame
    const state = vis >= 0.6 ? 'in' : r.top < off ? 'above' : 'below'
    if (el.dataset.state !== state) el.dataset.state = state
    // "Leaving" is a screen that is going, not one that is still arriving: it depends on which way its share of the frame moves.
    const prev = lastVis.get(el) ?? vis
    lastVis.set(el, vis)
    const leaving = vis > prev + 0.001 ? false : vis < prev - 0.001 ? vis < 0.93 : el.hasAttribute('data-leaving')
    el.toggleAttribute('data-leaving', state === 'in' && leaving)
  }
}
const lastVis = new WeakMap<HTMLElement, number>()

function clearStates(screens: HTMLElement[]): void {
  for (const el of screens) {
    el.removeAttribute('data-state')
    el.removeAttribute('data-leaving')
  }
}

/**
 * What the scroller is set up for (#1759). The effect collects the screens' elements once per run, so it must run again
 * whenever the set of screens changes, not only their number: one screen dropping out as another comes in keeps the count
 * and would leave the scroller holding detached elements. The elements are collected again and observed again; no screen
 * is remounted (that is `actsKey`'s business, and only in the pinned layout).
 */
export function actsRunKey(mode: ActsMode, count: number, endPanel: boolean | undefined, screensKey = ''): string {
  return [mode, count, endPanel !== false, screensKey].join('|')
}

interface Options {
  mode: ActsMode
  /** The screens' ids joined, in order (#1759): the scroller is set up again when this changes, even if `count` does not. */
  screensKey?: string
  gameRef: RefObject<HTMLElement>
  /** Number of timed screens (game rounds, or story screens). */
  count: number
  /**
   * True (default, the challenge): one more, untimed panel follows the timed ones (the end screen).
   * False: every panel is timed. Panels are the elements with a `data-panel` attribute, in order.
   */
  endPanel?: boolean
  /** Whether round i has a confirmed answer: only answered rounds get a reveal hold. */
  isAnswered: (round: number) => boolean
  onActive: (round: number) => void
  /** The scroll settled on a hold. */
  onSettled: (hold: Hold) => void
  /** Smooth scrolling is allowed (not reduced motion). */
  smooth: boolean
  /**
   * The challenge's beats (#899): the chart draw, the question and the reveal are played by the round itself on a clock, not
   * scrubbed by the scroll, so the timeline leaves --draw, --reveal and the question block alone.
   */
  beats?: boolean
}

export interface ActsApi {
  holds: () => Hold[]
  goToRound: (round: number, duration?: number) => void
  goToReveal: (round: number) => void
  goToStop: (round: number, stop: ChallengeStop) => void
  /** Freeze or release scrolling (a popover is open). */
  lock: (locked: boolean) => void
}

const clamp = (n: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, n))

/** Distance from the top of the window to the bottom of the site header and the sticky HUD bar. */
function frameOffset(game: HTMLElement): number {
  const header = document.querySelector<HTMLElement>('.site-header')
  const top = game.querySelector<HTMLElement>('.stance-top')
  return (header?.offsetHeight ?? 0) + (top?.offsetHeight ?? 0)
}

/**
 * Scroll position where a pinned screen is settled, read from its pin spacer.
 * A pinned screen's own box is `position: fixed`, so its rectangle plus the current scroll is wherever the page
 * happens to be, not where that screen lives. The spacer stays in the document. Used when landing so a refresh
 * cannot leave the bar on Overview while the page shows a later figure (#1501).
 */
export function settledPinScroll(act: HTMLElement, game: HTMLElement): number | null {
  const spacer = act.closest('.pin-spacer') as HTMLElement | null
  if (!spacer) return null
  const top = spacer.getBoundingClientRect().top + window.scrollY
  const travel = Math.max(0, spacer.offsetHeight - act.offsetHeight)
  return Math.max(0, Math.round(top - frameOffset(game) + travel * QUESTION_HOLD))
}

/** The screen whose pin spacer contains the current scroll, or null before the pins exist. */
export function visiblePinnedRound(game: HTMLElement): number | null {
  const y = window.scrollY
  const spacers = game.querySelectorAll<HTMLElement>('.pin-spacer')
  for (const spacer of spacers) {
    const rect = spacer.getBoundingClientRect()
    const top = rect.top + y
    if (y >= top - 8 && y < top + rect.height - 8) {
      const n = Number(spacer.querySelector<HTMLElement>('[data-panel]')?.dataset.panel)
      if (Number.isFinite(n)) return n
    }
  }
  return null
}

/**
 * The shared scrolling engine of the Data Center Challenge (rounds) and the Data Center Story (screens): a screen is any
 * element with `data-panel`, using the `.stance-card`, `.stance-word`, `.stance-head`, `.stance-right`, `.stance-grid`,
 * `.stance-qblock`, `.stance-reveal` and `.stance-nav` hooks that the timeline animates. Only the challenge has reveal holds
 * (`isAnswered`) and a cover; a story passes `endPanel: false` or `isAnswered: () => false` and gets one hold per screen.
 *
 * The game's scrolling. Pinned mode (the kinetic reference's technique): Lenis for inertial scrolling, driven from the
 * gsap ticker; every round is an act pinned for about 280 % of the frame while a timeline scrubs through its beats
 * (category card and round word, chart build, title words, question hold, reveal, exit); the scroll glides to the hold points
 * and one gesture never passes the next one.
 * Snap mode (phones): full-height screens and the browser's own scroll snap, so touch momentum and the address bar are the
 * browser's business; the screen in view is marked and stance.css plays its entrance and exit.
 * Stacked mode (reduced motion): plain panels, native scrolling, IntersectionObserver for the round in view.
 * Everything created here is torn down on unmount, so no other page is affected.
 */
export function useActs(opts: Options): ActsApi {
  const o = useRef(opts)
  o.current = opts
  const api = useRef<ActsApi>({ holds: () => [], goToRound: () => {}, goToReveal: () => {}, goToStop: () => {}, lock: () => {} })

  const { mode, count, gameRef } = opts
  const runKey = actsRunKey(mode, count, opts.endPanel, opts.screensKey)
  useEffect(() => {
    const game = gameRef.current
    if (!game || count === 0) return
    const acts = Array.from(game.querySelectorAll<HTMLElement>('[data-panel]'))
    const withEnd = o.current.endPanel !== false
    if (acts.length !== count + (withEnd ? 1 : 0)) return
    const last = acts.length - 1
    const endEl = withEnd ? acts[count]! : null

    const cover = game.querySelector<HTMLElement>('[data-cover]')

    if (mode !== 'pinned') {
      const snap = mode === 'snap'
      const screens = snap ? [...(cover ? [cover] : []), ...acts] : []
      const root = document.documentElement
      if (snap) root.classList.add(SNAP_CLASS)
      const holds = (): Hold[] => {
        const off = frameOffset(game)
        const out: Hold[] = []
        if (cover) {
          out.push({
            pos: Math.max(0, cover.getBoundingClientRect().top + window.scrollY - off),
            round: 0,
            kind: 'cover',
          })
        }
        acts.forEach((act, i) => {
          if (withEnd && i === count) {
            out.push({
              pos: Math.max(0, act.getBoundingClientRect().top + window.scrollY - off),
              round: count,
              kind: 'end',
            })
            return
          }
          const stops = Array.from(act.querySelectorAll<HTMLElement>('[data-stop]'))
          if (stops.length) {
            for (const el of stops) {
              const stop = el.dataset.stop as ChallengeStop | undefined
              if (!stop) continue
              out.push({
                pos: Math.max(0, el.getBoundingClientRect().top + window.scrollY - off),
                round: i,
                kind: stop === 'reveal' ? 'r' : 'q',
                stop,
              })
            }
          } else {
            out.push({
              pos: Math.max(0, act.getBoundingClientRect().top + window.scrollY - off),
              round: i,
              kind: 'q',
            })
          }
        })
        return out
      }
      // A move the page itself makes (Next, a key, a link) may cross several screens; a swipe may not (see `fence`).
      let programmatic = false
      const scrollToPos = (pos: number) => {
        if (Math.abs(pos - window.scrollY) > 2) programmatic = true
        window.scrollTo({ top: pos, behavior: o.current.smooth ? 'smooth' : 'auto' })
      }
      const goToStop = (round: number, stop: ChallengeStop) => {
        const h = holds().find((x) => x.round === round && x.stop === stop)
        if (h) {
          scrollToPos(h.pos)
          return
        }
        const act = acts[round]
        const el = act?.querySelector<HTMLElement>(`[data-stop="${stop}"]`)
        if (el) {
          const off = frameOffset(game)
          scrollToPos(Math.max(0, el.getBoundingClientRect().top + window.scrollY - off))
        }
      }
      const go = (round: number) => {
        const r = Math.min(Math.max(round, 0), last)
        const h = holds().find((x) => x.round === r && (x.kind === 'q' || x.kind === 'end'))
        if (!h) return
        scrollToPos(h.pos)
      }
      api.current = {
        holds,
        goToRound: go,
        goToReveal: (r) => goToStop(r, 'reveal'),
        goToStop,
        lock: () => {},
      }
      /** Scroll snap / fence / settle targets: one position per hold (cover, finding, question, reveal, end), not one per act. */
      const snapPositions = (): number[] =>
        holds()
          .map((h) => Math.round(h.pos))
          .sort((a, b) => a - b)
      // The hold the reader was resting on when the gesture began. Scroll snap stops a swipe at the next hold; this is the
      // backstop for a hard fling that carries past it: the page is put on that next hold and the fling ends there.
      let anchor: number | null = null
      const fence = () => {
        if (programmatic || anchor == null) return
        const ps = snapPositions()
        const y = window.scrollY
        let i = 0
        ps.forEach((p, k) => {
          if (Math.abs(p - anchor!) < Math.abs(ps[i]! - anchor!)) i = k
        })
        // Past the last screen (what follows the page) and above the first, the page scrolls freely.
        const hi = i < ps.length - 1 ? ps[i + 1]! : Infinity
        const lo = i > 0 ? ps[i - 1]! : -Infinity
        if (y > hi + 1) window.scrollTo({ top: hi, behavior: 'instant' as ScrollBehavior })
        else if (y < lo - 1) window.scrollTo({ top: lo, behavior: 'instant' as ScrollBehavior })
      }
      let settleTimer = 0
      const settle = () => {
        const pos = window.scrollY
        programmatic = false
        const rest = snapPositions().find((p) => Math.abs(p - pos) <= 8)
        if (rest != null) anchor = rest
        const h = holds().find((x) => Math.abs(x.pos - pos) <= 8)
        if (h) o.current.onSettled(h)
      }
      // Scrolling that belongs to something inside a screen (a long screen's own scroller, a bottom sheet) never moves the story
      // to another screen: the reader's gesture is in a block, not on the page, so what the page does meanwhile (a chained
      // overscroll, a sheet locking the body, a block growing) is not a screen change. Moves the reader asks for (Next, a key,
      // a progress segment) set `programmatic` and are not held back.
      let innerUntil = 0
      const modalOpen = () => document.querySelector('[role="dialog"][aria-modal="true"]') != null
      const inInner = (t: EventTarget | null): boolean => {
        for (let el = t as HTMLElement | null; el && el !== game && el !== document.body; el = el.parentElement) {
          if (el.getAttribute?.('role') === 'dialog') return true
          if (el.scrollHeight <= el.clientHeight + 1) continue
          const oy = getComputedStyle(el).overflowY
          if (oy === 'auto' || oy === 'scroll') return true
        }
        return false
      }
      const markInner = (e: Event) => {
        if (inInner(e.target)) innerUntil = performance.now() + 700
      }
      const innerEvents = ['touchstart', 'touchmove', 'touchend', 'wheel'] as const
      if (snap) innerEvents.forEach((n) => window.addEventListener(n, markInner, { passive: true, capture: true }))
      const heldInner = () => snap && !programmatic && (modalOpen() || performance.now() < innerUntil)
      const check = () => {
        if (heldInner()) {
          // Put the page back on the screen it rests on if the gesture chained out of the block and moved it.
          if (anchor != null && Math.abs(window.scrollY - anchor) > 2 && !modalOpen()) window.scrollTo({ top: anchor, behavior: 'instant' as ScrollBehavior })
          return
        }
        const off = frameOffset(game)
        const line = off + window.innerHeight * 0.35
        let idx = 0
        acts.forEach((el, i) => {
          if (el.getBoundingClientRect().top <= line) idx = i
        })
        o.current.onActive(idx)
        if (snap) {
          fence()
          paintStates(game, screens)
          window.clearTimeout(settleTimer)
          settleTimer = window.setTimeout(settle, 140)
        }
      }
      // A mouse wheel or trackpad on a narrow window: scroll snap alone lets one hard flick pass several screens, so a wheel
      // gesture is turned into exactly one screen. A block that can still scroll that way keeps the wheel, and so does the
      // page beyond the first and last screens.
      let wheelLast = 0
      let wheelArmed = true
      let wheelAt = 0
      const onWheel = (e: WheelEvent) => {
        if (e.ctrlKey || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return
        const now = performance.now()
        const quiet = now - wheelLast > 150
        wheelLast = now
        // A modal sheet owns the wheel: the story behind it does not move. A block that scrolls keeps the wheel, at its ends too
        // (it never hands the gesture to the page; Next, Back, the keys and a sideways swipe change the screen).
        if (modalOpen()) {
          e.preventDefault()
          return
        }
        if (inInner(e.target)) return
        const y = window.scrollY
        const hs = holds()
        const next = e.deltaY > 0 ? hs.find((h) => h.pos > y + 4) : [...hs].reverse().find((h) => h.pos < y - 4)
        if (!next) return
        e.preventDefault()
        if (quiet || now - wheelAt > 1500) wheelArmed = true
        if (!wheelArmed) return
        wheelArmed = false
        wheelAt = now
        programmatic = true
        window.scrollTo({ top: next.pos, behavior: o.current.smooth ? 'smooth' : 'auto' })
      }
      if (snap) window.addEventListener('wheel', onWheel, { passive: false })
      const io = typeof IntersectionObserver !== 'undefined' ? new IntersectionObserver(check, { threshold: [0, 0.25, 0.5, 0.75, 1] }) : null
      acts.forEach((a) => io?.observe(a))
      window.addEventListener('scroll', check, { passive: true })
      window.addEventListener('resize', check)
      check()
      return () => {
        io?.disconnect()
        window.clearTimeout(settleTimer)
        window.removeEventListener('scroll', check)
        window.removeEventListener('resize', check)
        window.removeEventListener('wheel', onWheel)
        innerEvents.forEach((n) => window.removeEventListener(n, markInner, { capture: true }))
        root.classList.remove(SNAP_CLASS)
        clearStates(screens)
        api.current = { holds: () => [], goToRound: () => {}, goToReveal: () => {}, goToStop: () => {}, lock: () => {} }
      }
    }

    gsap.registerPlugin(ScrollTrigger)
    ScrollTrigger.config({ ignoreMobileResize: true })
    const lenis = new Lenis({ lerp: 0.11, smoothWheel: true, syncTouch: false })
    // Until the player first touches the page, nothing snaps: the opening round plays its own arrival instead.
    let interacted = false
    const mark = () => {
      interacted = true
    }
    window.addEventListener('wheel', mark, { passive: true })
    window.addEventListener('touchstart', mark, { passive: true })
    window.addEventListener('keydown', mark)
    // The hold the reader last rested on. One gesture never carries past the hold next to it (see `limit`).
    let anchor: number | null = null
    // A move the page itself is making (Continue, a rail stop, a key): it may cross several screens.
    let programmatic = false
    let progTimer = 0
    const settleAt = () => {
      const pos = window.scrollY
      const h = holds().find((x) => Math.abs(x.pos - pos) <= 8)
      if (h) {
        anchor = h.pos
        o.current.onSettled(h)
      }
    }
    lenis.on('scroll', ScrollTrigger.update)
    // Snapping to the holds is done through Lenis (not ScrollTrigger's own snap tween, which fights Lenis's smoothing):
    // when scrolling has been still for 160 ms, glide to the hold in the direction the player was travelling.
    let snapTimer = 0
    let lastPos = window.scrollY
    let lastDir = 1
    const power2InOut = (t: number) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2)
    const maybeSnap = () => {
      if (!interacted || lenis.isStopped) return
      if (lenis.isScrolling) {
        snapTimer = window.setTimeout(maybeSnap, 80)
        return
      }
      const pos = window.scrollY
      const ps = holds()
        .map((h) => h.pos)
        .sort((a, b) => a - b)
      if (!ps.length) return
      // Past the last hold (the end screen and what follows it, such as the story's "Next story" card, #1102) the page
      // scrolls freely, as in `limit`: snapping here would pull the reader back onto the end screen.
      if (pos > ps[ps.length - 1]! + 6) return
      const pick =
        lastDir >= 0 ? (ps.find((p) => p >= pos - 6) ?? ps[ps.length - 1]!) : ([...ps].reverse().find((p) => p <= pos + 6) ?? ps[0]!)
      if (Math.abs(pick - pos) <= 1) {
        settleAt()
        return
      }
      const dist = Math.abs(pick - pos)
      lenis.scrollTo(pick, {
        duration: Math.min(0.62, Math.max(0.34, dist / 4000)),
        easing: power2InOut,
        onComplete: settleAt,
      })
    }
    // A hard flick of the wheel or trackpad stops at the next screen instead of flying past several: once the scroll is headed
    // beyond the hold next to the one the reader was on, it is taken there and held until it arrives.
    const limit = () => {
      const ps = holds()
        .map((h) => h.pos)
        .sort((a, b) => a - b)
      if (ps.length < 2) return
      const from = anchor ?? window.scrollY
      let i = 0
      ps.forEach((p, k) => {
        if (Math.abs(p - from) < Math.abs(ps[i]! - from)) i = k
      })
      // Past the last hold (the end screen and what follows it) the page scrolls freely.
      const hi = i < ps.length - 1 ? ps[i + 1]! : Infinity
      const lo = i > 0 ? ps[i - 1]! : -Infinity
      const target = lenis.targetScroll
      const bound = target > hi + 2 ? hi : target < lo - 2 ? lo : null
      if (bound == null) return
      programmatic = true
      window.clearTimeout(snapTimer)
      window.clearTimeout(progTimer)
      const done = () => {
        window.clearTimeout(progTimer)
        programmatic = false
        settleAt()
      }
      lenis.scrollTo(bound, { duration: 0.55, easing: power2InOut, lock: true, onComplete: done })
      progTimer = window.setTimeout(done, 900)
    }
    lenis.on('scroll', () => {
      const pos = window.scrollY
      if (Math.abs(pos - lastPos) > 0.5) lastDir = pos > lastPos ? 1 : -1
      lastPos = pos
      if (programmatic) return
      window.clearTimeout(snapTimer)
      snapTimer = window.setTimeout(maybeSnap, 160)
      if (interacted) limit()
    })
    const tick = (time: number) => lenis.raf(time * 1000)
    gsap.ticker.add(tick)
    gsap.ticker.lagSmoothing(0)

    const triggers: Array<ScrollTrigger | undefined> = []
    let primeId = 0
    const hasCover = Boolean(cover)
    // The screens the timeline does not pin (the cover and the end screen) get their entrance and exit from their state.
    const loose = [cover, withEnd ? acts[count]! : null].filter((e): e is HTMLElement => e != null)
    const holds = (): Hold[] => {
      const out: Hold[] = hasCover ? [{ pos: 0, round: 0, kind: 'cover' }] : []
      for (let i = 0; i < count; i++) {
        const st = triggers[i]
        if (!st) continue
        const span = st.end - st.start
        // The three-stop rhythm (finding, question, reveal) only where a screen asks for it with [data-stop], as on the
        // flow layout. Story screens have one hold, at QUESTION_HOLD, where the headline has risen: an early 'finding'
        // hold at 8% sat before the headline's reveal (22-46%), so the story landed on blank screens and snapped between
        // two holds per screen (#991).
        const threeStops = Boolean(acts[i]?.querySelector('[data-stop]'))
        if (threeStops) out.push({ pos: Math.round(st.start + 0.08 * span), round: i, kind: 'q', stop: 'finding' })
        out.push({ pos: Math.round(st.start + QUESTION_HOLD * span), round: i, kind: 'q', ...(threeStops ? { stop: 'question' as const } : {}) })
        if (o.current.isAnswered(i)) out.push({ pos: Math.round(st.start + REVEAL_HOLD * span), round: i, kind: 'r', stop: 'reveal' })
      }
      if (endEl) out.push({ pos: Math.max(0, Math.round(endEl.getBoundingClientRect().top + window.scrollY - frameOffset(game))), round: count, kind: 'end' })
      return out
    }
    const scrollToPos = (pos: number, duration = 0.9) => {
      interacted = true
      programmatic = true
      window.clearTimeout(progTimer)
      const done = () => {
        window.clearTimeout(progTimer)
        programmatic = false
        settleAt()
      }
      lenis.scrollTo(pos, { duration, onComplete: done })
      progTimer = window.setTimeout(done, duration * 1000 + 400)
    }
    const goToStop = (round: number, stop: ChallengeStop) => {
      const h = holds().find((x) => x.round === round && x.stop === stop)
      if (h) {
        scrollToPos(h.pos)
        return
      }
      const act = acts[round]
      const el = act?.querySelector<HTMLElement>(`[data-stop="${stop}"]`)
      if (el) {
        const pos = Math.max(0, el.getBoundingClientRect().top + window.scrollY - frameOffset(game))
        scrollToPos(pos)
      }
    }
    api.current = {
      holds,
      goToRound: (r, d) => {
        const h = holds().find((x) => x.round === Math.min(Math.max(r, 0), last) && (x.kind === 'q' || x.kind === 'end'))
        if (h) scrollToPos(h.pos, d)
      },
      goToReveal: (r) => goToStop(r, 'reveal'),
      goToStop,
      lock: (locked) => (locked ? lenis.stop() : lenis.start()),
    }

    const syncs: Array<() => void> = []
    const ctx = gsap.context(() => {
      acts.slice(0, count).forEach((act, i) => {
        const q = <T extends Element = HTMLElement>(sel: string) => act.querySelector<T>(sel)
        const card = q('.stance-card')
        const word = q('.stance-word')
        const right = q('.stance-right')
        const qblock = Array.from(act.querySelectorAll('.stance-qblock, .stance-reveal, .stance-nav'))
        const grid = q('.stance-grid')
        const head = q('.stance-head')
        const draw = { v: 0 }
        const reveal = { v: 0 }
        // The headline's words rise out of their masks with the scroll (stance.css reads --title per word).
        const title = { v: 0 }
        act.style.setProperty('--title', '0')
        // The three values are written from the timeline as a whole, not from each tween: a timeline that starts part-way
        // through (a deep link, a restored scroll position) renders without firing its tweens' own callbacks.
        const sync = () => {
          act.style.setProperty('--title', title.v.toFixed(3))
          if (o.current.beats) return
          act.style.setProperty('--draw', draw.v.toFixed(3))
          act.style.setProperty('--reveal', reveal.v.toFixed(3))
        }
        syncs.push(sync)
        const beats = Boolean(o.current.beats)
        if (!beats) {
          act.style.setProperty('--draw', '0')
          act.style.setProperty('--reveal', '0')
        }
        const tl = gsap.timeline({
          defaults: { ease: 'none' },
          onUpdate: sync,
          scrollTrigger: {
            onRefresh: sync,
            trigger: act,
            start: () => `top top+=${frameOffset(game)}`,
            end: () => `+=${Math.round(act.offsetHeight * DIST)}`,
            pin: true,
            scrub: 0.3,
            anticipatePin: 1,
            invalidateOnRefresh: true,
          },
        })
        // (a) the category card and the round word arrive; the word drifts at its own, slower pace and cross-fades
        if (card) tl.fromTo(card, { x: -90, opacity: 0 }, { x: 0, opacity: 1, duration: 0.16, ease: 'expo.out' }, 0)
        if (word) {
          tl.fromTo(word, { opacity: 0 }, { opacity: 1, duration: 0.18 }, 0)
          tl.fromTo(word, { yPercent: 30, scale: 0.92 }, { yPercent: -14, scale: 1, duration: 1 }, 0)
          tl.to(word, { opacity: 0, duration: 0.06 }, 0.94)
        }
        // (b) the chart builds with the scroll
        if (right) tl.fromTo(right, { opacity: 0, y: 48 }, { opacity: 1, y: 0, duration: 0.14, ease: 'expo.out' }, 0.1)
        if (!beats) tl.to(draw, { v: 1, duration: 0.34 }, 0.16)
        // (c) the headline, then the statement, resolve to a sharp hold
        if (head) tl.fromTo(head, { opacity: 0, y: 44 }, { opacity: 1, y: 0, duration: 0.2, ease: 'expo.out' }, 0.22)
        tl.to(title, { v: 1, duration: 0.24, ease: 'power2.out' }, 0.22)
        // the statement resolves to a sharp hold with the answers
        if (qblock.length && !beats) tl.fromTo(qblock, { opacity: 0, y: 36, filter: 'blur(10px)' }, { opacity: 1, y: 0, filter: 'blur(0px)', duration: 0.2, ease: 'expo.out' }, 0.36)
        // (d) the reveal bars extend
        if (!beats) tl.to(reveal, { v: 1, duration: 0.18 }, 0.7)
        // (e) exit
        if (grid) tl.to(grid, { opacity: 0.3, y: -28, duration: 0.07 }, 0.93)
        triggers[i] = tl.scrollTrigger as ScrollTrigger
      })

      const rail = game
      // The trigger reports once as it is created, from positions measured before the pinned page has its full height; that
      // report often names the last screen, which wrote `?screen=verdict` (#999). Screens count from the next frame on.
      let primed = false
      primeId = requestAnimationFrame(() => (primeId = requestAnimationFrame(() => (primed = true))))
      const master = ScrollTrigger.create({
        start: 0,
        end: 'max',
        onUpdate: (self) => {
          const max = ScrollTrigger.maxScroll(window)
          rail.style.setProperty('--progress', max > 0 ? clamp(self.scroll() / max).toFixed(4) : '0')
          const pos = self.scroll()
          let best = 0
          let bestD = Infinity
          for (const h of holds()) {
            if (h.kind === 'r' || h.kind === 'cover') continue
            const d = Math.abs(h.pos - pos)
            if (d < bestD) {
              bestD = d
              best = h.round
            }
          }
          // A refresh measures with the page scrolled to the top, then puts it back: that pass is not the reader's position, and
          // taking it would make a deep-linked screen give way to the first one (#997).
          if (primed && !(ScrollTrigger as unknown as { isRefreshing?: boolean }).isRefreshing) o.current.onActive(best)
          paintStates(game, loose)
        },
      })
      triggers.push(master)
    }, game)

    ScrollTrigger.refresh()
    syncs.forEach((f) => f())
    paintStates(game, loose)
    const onResize = () => ScrollTrigger.refresh()
    const tb = game.querySelector('.stance-top')
    // Refreshed on the next frame, not inside the observer's callback (#1731): a refresh re-sets every pin, which changes
    // the document's height while the browser is still handing out size changes, and WebKit then reports
    // "ResizeObserver loop completed with undelivered notifications".
    let refreshFrame = 0
    const refreshLater = () => {
      cancelAnimationFrame(refreshFrame)
      refreshFrame = requestAnimationFrame(() => ScrollTrigger.refresh())
    }
    const ro = typeof ResizeObserver !== 'undefined' && tb ? new ResizeObserver(refreshLater) : null
    if (tb) ro?.observe(tb)
    window.addEventListener('orientationchange', onResize)

    return () => {
      cancelAnimationFrame(primeId)
      window.clearTimeout(snapTimer)
      window.clearTimeout(progTimer)
      clearStates(loose)
      window.removeEventListener('wheel', mark)
      window.removeEventListener('touchstart', mark)
      window.removeEventListener('keydown', mark)
      window.removeEventListener('orientationchange', onResize)
      cancelAnimationFrame(refreshFrame)
      ro?.disconnect()
      ctx.revert()
      triggers.forEach((t) => t?.kill())
      acts.forEach((a) => {
        a.style.removeProperty('--draw')
        a.style.removeProperty('--reveal')
        a.style.removeProperty('--title')
      })
      gsap.ticker.remove(tick)
      gsap.ticker.lagSmoothing(500, 33)
      lenis.destroy()
      api.current = { holds: () => [], goToRound: () => {}, goToReveal: () => {}, goToStop: () => {}, lock: () => {} }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runKey, gameRef])

  const holds = useCallback(() => api.current.holds(), [])
  const goToRound = useCallback((r: number, d?: number) => api.current.goToRound(r, d), [])
  const goToReveal = useCallback((r: number) => api.current.goToReveal(r), [])
  const goToStop = useCallback((r: number, stop: ChallengeStop) => api.current.goToStop(r, stop), [])
  const lock = useCallback((l: boolean) => api.current.lock(l), [])
  return useMemo(() => ({ holds, goToRound, goToReveal, goToStop, lock }), [holds, goToRound, goToReveal, goToStop, lock])
}

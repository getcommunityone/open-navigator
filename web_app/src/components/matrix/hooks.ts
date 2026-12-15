import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { parseOff, toggleSeries, writeOff } from '../../utils/matrixTable'
import type { MatrixCtx, SectionId } from './types'

/** What a section tells its figure: has the section entered view yet, and the section element (for scroll-scrubbed charts). */
export const SectionContext = createContext<{ seen: boolean; el: HTMLElement | null }>({ seen: true, el: null })
export const useSection = () => useContext(SectionContext)

/** True once the element has been at least `threshold` visible. Stays true (each section animates in once). */
export function useInViewOnce(ref: RefObject<Element>, threshold = 0.12, rootMargin?: string): boolean {
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === 'undefined')
  useEffect(() => {
    const el = ref.current
    if (seen || !el) return
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setSeen(true)
          io.disconnect()
        }
      },
      { threshold, rootMargin },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [ref, seen, threshold, rootMargin])
  return seen
}

/**
 * Where an element is now (#920), for entrances that replay: `live` while at least `threshold` of it is in view (inside
 * `rootMargin`) or it fills half the window, and `away` once it has been live and then left the window completely, until it
 * is live again. An element that has never been live is neither. Without IntersectionObserver it is always live.
 */
export interface InViewState {
  live: boolean
  away: boolean
  seen: boolean
}
type Seen = Pick<IntersectionObserverEntry, 'isIntersecting' | 'intersectionRatio' | 'intersectionRect' | 'rootBounds'>

/** One observer reading applied to a screen's state (pure; `useInViewLive`). */
export function inViewStep(cur: InViewState, e: Seen, threshold = 0.25): InViewState {
  // A screen taller than four windows never shows a quarter of itself: it is live while it fills half the window.
  const fills = e.rootBounds != null && e.intersectionRect.height >= e.rootBounds.height * 0.5
  const live = e.isIntersecting && (e.intersectionRatio >= threshold || fills)
  const seen = cur.seen || live
  // Away holds until the screen is live again, so a returning figure's intro starts as the screen rises in, not under the fade.
  const away = seen && (!e.isIntersecting || (cur.away && !live))
  return cur.live === live && cur.away === away && cur.seen === seen ? cur : { live, away, seen }
}

/** One observer reading applied to a title (pure; `useTitleShown`): shown at 20% in view, back only once fully out. */
export function titleStep(cur: boolean, e: Pick<IntersectionObserverEntry, 'isIntersecting' | 'intersectionRatio'>): boolean {
  if (e.isIntersecting && e.intersectionRatio >= 0.2) return true
  if (!e.isIntersecting) return false
  return cur
}

export function useInViewLive(ref: RefObject<Element>, threshold = 0.25, rootMargin?: string): { live: boolean; away: boolean } {
  const [state, setState] = useState<InViewState>(() => ({ live: typeof IntersectionObserver === 'undefined', away: false, seen: false }))
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(
      (entries) => {
        const e = entries[entries.length - 1]
        if (!e) return
        setState((cur) => inViewStep(cur, e, threshold))
      },
      { threshold: [0, 0.02, 0.05, 0.1, 0.15, 0.2, threshold], rootMargin },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [ref, threshold, rootMargin])
  return { live: state.live, away: state.away }
}

/**
 * When a title plays its entrance: when 20% of it is in view above the bottom 10% of the viewport. These are the reference's
 * own numbers (its `[data-reveal]` observer: threshold 0.20, rootMargin 0 0 -10% 0), applied to the title block itself so a
 * very tall section cannot delay it. Since #920 it goes back once the title has left the window completely, so the entrance
 * replays when the reader returns; a filter change, which does not move the title, never replays it.
 */
export function useTitleShown(ref: RefObject<Element>): boolean {
  const [shown, setShown] = useState(() => typeof IntersectionObserver === 'undefined')
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(
      (entries) => {
        const e = entries[entries.length - 1]
        if (!e) return
        setShown((cur) => titleStep(cur, e))
      },
      { threshold: [0, 0.2], rootMargin: '0px 0px -10% 0px' },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [ref])
  return shown
}

/**
 * A chart height that fits the window: `preferred`, or what is left of the viewport after `reserve` px of header, story bar,
 * controls and caption (never under `min`). Only on a desktop-width window, where a section is one screen; elsewhere `preferred`.
 */
export function useFitHeight(preferred: number, reserve: number, min = 230): number {
  const calc = () => (typeof window === 'undefined' || window.innerWidth < 1024 ? preferred : Math.round(Math.max(min, Math.min(preferred, window.innerHeight - reserve))))
  const [h, setH] = useState(calc)
  useEffect(() => {
    const on = () => setH(calc())
    on()
    window.addEventListener('resize', on)
    return () => window.removeEventListener('resize', on)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preferred, reserve, min])
  return h
}

/** Width in px of an element, kept current with a ResizeObserver. */
export function useElementWidth(ref: RefObject<HTMLElement>, fallback = 560): number {
  const [w, setW] = useState(fallback)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const read = () => {
      const x = Math.round(el.getBoundingClientRect().width)
      if (x > 0) setW(x)
    }
    read()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(read)
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return w
}

/**
 * Interactive-legend state for one chart: the hidden series (kept in `?off=<section>:<series>,...`), the toggle that keeps
 * at least one series on, and the hovered/focused series (`hot`) that the chart highlights while it dims the others.
 */
export function useSeries(ctx: Pick<MatrixCtx, 'sp' | 'updateQP'>, section: SectionId, keys: readonly string[]) {
  const raw = ctx.sp.get('off')
  const off = useMemo(() => {
    const p = parseOff(raw, section)
    return new Set([...p].filter((k) => keys.includes(k)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [raw, section, keys.join('|')])
  const [hotRaw, setHot] = useState<string | null>(null)
  // A hidden series can still be under the pointer right after it was clicked off; it must not dim everything else.
  const hot = hotRaw && !off.has(hotRaw) ? hotRaw : null
  const toggle = useCallback(
    (key: string) =>
      ctx.updateQP('off', (latest) => {
        const current = new Set([...parseOff(latest, section)].filter((k) => keys.includes(k)))
        return writeOff(latest, section, toggleSeries(current, key, keys))
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [section, keys.join('|'), ctx.updateQP],
  )
  return { off, hot, setHot, toggle, on: (k: string) => !off.has(k) }
}

/** A stable per-mount ref counter helper: run `fn` once when `ready` first becomes true. */
export function useOnce(ready: boolean, fn: () => void): void {
  const done = useRef(false)
  useEffect(() => {
    if (ready && !done.current) {
      done.current = true
      fn()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready])
}

/**
 * Pure controller behind `useDebouncedQueryParam` (#894): keeps typing in local
 * state so keystrokes never replace the URL (or re-render sibling sections), then
 * commits once after `delayMs` of inactivity or immediately on `flush()` (blur).
 */
export function createDebouncedParamSync(
  initialUrlValue: string,
  commit: (value: string) => void,
  onValue: (value: string) => void,
  delayMs = 250,
) {
  let value = initialUrlValue
  let timer: ReturnType<typeof setTimeout> | null = null
  let dirty = false
  let lastCommitted: string | null = null

  const clear = () => {
    if (timer != null) {
      clearTimeout(timer)
      timer = null
    }
  }

  const flush = () => {
    clear()
    if (!dirty) return
    dirty = false
    lastCommitted = value
    commit(value)
  }

  const onChange = (next: string) => {
    value = next
    dirty = true
    onValue(next)
    clear()
    timer = setTimeout(flush, delayMs)
  }

  const syncFromUrl = (urlValue: string) => {
    if (dirty) return
    if (lastCommitted !== null && urlValue === lastCommitted) {
      lastCommitted = null
      return
    }
    lastCommitted = null
    if (urlValue !== value) {
      value = urlValue
      onValue(urlValue)
    }
  }

  const dispose = () => {
    clear()
  }

  return {
    getValue: () => value,
    onChange,
    flush,
    syncFromUrl,
    dispose,
  }
}

/**
 * Keep a URL-backed text filter responsive while typing (#894): every keystroke
 * updates local state only (zero parent/sibling re-renders); the URL updates
 * once typing pauses or the field blurs, and external URL changes (refresh,
 * back/forward) sync back into the input.
 */
export function useDebouncedQueryParam(
  urlValue: string,
  commit: (value: string) => void,
  delayMs = 250,
): { value: string; onChange: (next: string) => void; flush: () => void } {
  const [value, setValue] = useState(urlValue)
  const commitRef = useRef(commit)
  commitRef.current = commit
  const ctrlRef = useRef<ReturnType<typeof createDebouncedParamSync> | null>(null)
  if (!ctrlRef.current) {
    ctrlRef.current = createDebouncedParamSync(urlValue, (v) => commitRef.current(v), setValue, delayMs)
  }
  useEffect(() => {
    ctrlRef.current?.syncFromUrl(urlValue)
  }, [urlValue])
  useEffect(() => () => ctrlRef.current?.dispose(), [])
  const onChange = useCallback((next: string) => ctrlRef.current?.onChange(next), [])
  const flush = useCallback(() => ctrlRef.current?.flush(), [])
  return { value, onChange, flush }
}

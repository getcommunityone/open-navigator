import { useEffect, useRef, type RefObject } from 'react'
import { captureDomBoxes, MAX_MEASURED } from '../../utils/boxFlight'
import { useBoxFlight } from './BoxFlightProvider'

const MAX_SNAPSHOT_AGE_MS = 1500

/**
 * Capture the outgoing panel at the start of navigation, while its tiles are still in view.
 * Scroll-driven transitions can also use live outgoing tiles when they remain visible.
 */
export function useStoryBoxTransition(
  rootRef: RefObject<HTMLElement | null>,
  active: number,
  reduced: boolean,
): void {
  const flight = useBoxFlight()
  const prevActive = useRef<number | null>(null)
  const snapshot = useRef<{
    panel: Element
    boxes: ReturnType<typeof captureDomBoxes>
    at: number
    width: number
    height: number
  } | null>(null)

  useEffect(() => {
    if (reduced) return
    const root = rootRef.current
    if (!root) return
    const capture = () => {
      const panel = root.querySelector(`[data-panel="${active}"]`)
      if (!panel || flight.isFlying) return
      snapshot.current = {
        panel,
        boxes: captureDomBoxes(panel, MAX_MEASURED, false, true),
        at: performance.now(),
        width: window.innerWidth,
        height: window.innerHeight,
      }
    }
    const invalidate = () => { snapshot.current = null }
    root.addEventListener('pointerdown', capture, true)
    window.addEventListener('keydown', capture, true)
    root.addEventListener('scroll', invalidate, true)
    window.addEventListener('resize', invalidate)
    return () => {
      root.removeEventListener('pointerdown', capture, true)
      window.removeEventListener('keydown', capture, true)
      root.removeEventListener('scroll', invalidate, true)
      window.removeEventListener('resize', invalidate)
    }
  }, [rootRef, active, reduced, flight])

  useEffect(() => {
    const prev = prevActive.current
    prevActive.current = active
    if (reduced || prev == null || prev === active) return
    const panel = rootRef.current?.querySelector(`[data-panel="${prev}"]`)
    const saved = snapshot.current
    snapshot.current = null
    const recent = saved && saved.panel === panel && saved.width === window.innerWidth &&
      saved.height === window.innerHeight && performance.now() - saved.at <= MAX_SNAPSHOT_AGE_MS
    const boxes = recent ? saved.boxes : panel ? captureDomBoxes(panel, MAX_MEASURED, false, true) : []
    flight.launch({ boxes, targetSelector: `.stance-story [data-panel="${active}"]` })
  }, [rootRef, active, reduced, flight])
}

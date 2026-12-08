import { useCallback, useRef, type PointerEvent } from 'react'
import { fingerPressRecent, isFingerPointer } from '../utils/touchOnly'

/**
 * Whether the press in progress came from a finger (#1252), read from the press itself rather than from `(hover)`. Put
 * `onPointerDownCapture` on the map's wrapper; `fingerNow()` is then true for the emulated hover and click that follow a
 * finger tap, and false after any mouse press.
 */
export function useFingerPress() {
  const lastFingerAt = useRef<number | null>(null)
  const onPointerDownCapture = useCallback((e: PointerEvent) => {
    lastFingerAt.current = isFingerPointer(e.pointerType) ? performance.now() : null
  }, [])
  const fingerNow = useCallback(() => fingerPressRecent(lastFingerAt.current, performance.now()), [])
  return { onPointerDownCapture, fingerNow }
}

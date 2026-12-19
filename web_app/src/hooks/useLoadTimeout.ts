import { useCallback, useEffect, useState } from 'react'

/** Default time before a pending section shows a retryable error instead of an endless skeleton. */
export const LOAD_TIMEOUT_MS = 12_000

/**
 * Tracks whether an active load has stayed pending longer than `timeoutMs`.
 * Resets automatically when `active` becomes false or when `reset()` is called (e.g. on Retry).
 */
export function useLoadTimeout(active: boolean, timeoutMs: number = LOAD_TIMEOUT_MS): { timedOut: boolean; reset: () => void } {
  const [timedOut, setTimedOut] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    setTimedOut(false)
    if (!active) return
    const timer = window.setTimeout(() => setTimedOut(true), timeoutMs)
    return () => window.clearTimeout(timer)
  }, [active, timeoutMs, attempt])

  const reset = useCallback(() => {
    setTimedOut(false)
    setAttempt((n) => n + 1)
  }, [])

  return { timedOut: active && timedOut, reset }
}

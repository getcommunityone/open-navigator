import { useEffect, type RefObject } from 'react'
import { track } from './analytics'

/**
 * `action_shown` (#4253): sent once when `ref` has been on the screen for a second, so a page flicked past doesn't count. A new
 * `recordKey` is a new record and counts again; the key stays in the page and is never sent. Sends nothing while `actionType`
 * is null.
 */
export function useActionShown(
  ref: RefObject<HTMLElement | null>,
  { recordType, actionType, recordKey, where = 'block' }: { recordType: string; actionType: string | null; recordKey: string; where?: 'block' | 'bar' },
): void {
  useEffect(() => {
    const el = ref.current
    if (!el || !actionType || typeof IntersectionObserver === 'undefined') return
    let timer: number | undefined
    const io = new IntersectionObserver(
      (entries) => {
        const seen = entries[entries.length - 1]?.isIntersecting
        window.clearTimeout(timer)
        if (!seen) return
        timer = window.setTimeout(() => {
          io.disconnect()
          track('action_shown', { record_type: recordType, action_type: actionType, method: where })
        }, 1000)
      },
      { threshold: 0.2 },
    )
    io.observe(el)
    return () => {
      window.clearTimeout(timer)
      io.disconnect()
    }
  }, [ref, recordType, actionType, recordKey, where])
}

/** `action_clicked` (#4253): the press itself. What came of it is the action's own event. */
export function actionClicked(recordType: string, actionType: string, where: 'block' | 'bar' = 'block'): void {
  track('action_clicked', { record_type: recordType, action_type: actionType, method: where })
}

/** True when a click landed on something that acts (a link or a button), not on the text around it. */
export const isControl = (target: EventTarget | null): boolean => target instanceof Element && Boolean(target.closest('a[href], button:not([disabled])'))

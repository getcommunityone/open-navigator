import { useEffect, useRef } from 'react'

/** How tall a transcript's list may be, so it fits on the screen with the video: beside it, or under it on a phone. */
export const TRANSCRIPT_LIST_HEIGHT = 'max-h-[45dvh] lg:max-h-[max(20rem,calc(100dvh-var(--site-header-h,0px)-19rem))]'

/** On a computer a long summary scrolls beside the video rather than running on under it (#5713). A phone shows it whole. */
export const SUMMARY_HEIGHT =
  'lg:max-h-[max(24rem,min(35rem,calc(100dvh-var(--site-header-h,0px)-12rem)))] lg:overflow-y-auto lg:pr-3'

/** After the reader scrolls the list, it is left alone this long before it follows the video again. */
const HOLD_MS = 8000

/** Where a list has to scroll to show one of its rows: null when the row already shows in full. */
export function rowScrollTop(listScroll: number, listHeight: number, rowTop: number, rowHeight: number): number | null {
  if (rowTop >= listScroll && rowTop + rowHeight <= listScroll + listHeight) return null
  return Math.max(0, rowTop - listHeight / 3)
}

/**
 * Keeps the line being spoken in view inside a transcript's own list (#5678). Only the list scrolls, never the page, so
 * the video stays where it is. `active` is the line's index, `on` is false while the list is hidden or searched.
 * Mark the line with `data-active="true"` and spread what comes back on the list.
 */
export function useFollowRow(active: number, on: boolean) {
  const ref = useRef<HTMLDivElement>(null)
  const heldUntil = useRef(0)
  const hold = () => {
    heldUntil.current = Date.now() + HOLD_MS
  }
  useEffect(() => {
    const list = ref.current
    if (!on || active < 0 || !list || Date.now() < heldUntil.current) return
    const row = list.querySelector<HTMLElement>('[data-active="true"]')
    if (!row) return
    const rowTop = row.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop
    const top = rowScrollTop(list.scrollTop, list.clientHeight, rowTop, row.offsetHeight)
    if (top != null) list.scrollTo({ top, behavior: 'smooth' })
  }, [active, on])
  return { ref, onWheel: hold, onTouchMove: hold }
}

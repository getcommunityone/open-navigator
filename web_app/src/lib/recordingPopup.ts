/** Where the recording's popup sits (#5679): large in the middle, then small in the corner once the reader scrolls. */

/** How far the page scrolls before an open video moves out of the way, in pixels. */
export const DOCK_AFTER = 60

/** True when the page has moved far enough from where the video was opened that the reader is reading, not watching. */
export function scrolledAway(from: number, now: number): boolean {
  return Math.abs(now - from) > DOCK_AFTER
}

/** Bottom left on a computer, so the Back button at the bottom right stays clear; the bottom edge on a phone. */
export function popupPlace(docked: boolean): string {
  return docked
    ? 'inset-x-0 bottom-0 sm:bottom-4 sm:left-4 sm:right-auto sm:w-96'
    : 'left-1/2 top-1/2 w-[92vw] max-w-4xl -translate-x-1/2 -translate-y-1/2'
}

/** True when at least half of the page's own video shows, so a moment can play there. */
export function isOnScreen(box: { top: number; bottom: number } | undefined, windowHeight: number): boolean {
  if (!box || box.bottom <= box.top) return false
  const shown = Math.min(box.bottom, windowHeight) - Math.max(box.top, 0)
  return shown >= (box.bottom - box.top) / 2
}

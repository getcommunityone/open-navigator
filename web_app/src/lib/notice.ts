// The one short message at the bottom of the screen, with Undo (#5593). One at a time: the newest takes the place of the
// one before it. `components/Notice.tsx` draws it.
import { useSyncExternalStore } from 'react'

export interface NoticeContent {
  text: string
  /** Puts back what was there before the press. It says so itself when it can't. */
  undo?: () => void | Promise<void>
  link?: { to: string; label: string }
}

export interface ShownNotice extends NoticeContent {
  id: number
  /** What the reader was on when they pressed, so the keyboard can go to Undo from there and back. */
  from: Element | null
}

/** How long it stays, unless the reader is on it. */
export const NOTICE_MS = 8_000
export const UNDO_FAILED = 'We couldn’t undo that. Please try again.'

let shown: ShownNotice | null = null
let made = 0
const watchers = new Set<() => void>()

function put(next: ShownNotice | null) {
  shown = next
  watchers.forEach((tell) => tell())
}

export function showNotice(content: NoticeContent): void {
  const on = typeof document === 'undefined' ? null : document.activeElement
  made += 1
  put({ ...content, id: made, from: on && on !== document.body ? on : null })
}

/** Takes the message away: whichever is up, or only the one with this id. */
export function clearNotice(id?: number): void {
  if (shown && (id === undefined || shown.id === id)) put(null)
}

/** Undo was pressed: the message goes at once, so it can't be pressed twice, and a failure is said in a new one. */
export async function undoNotice(notice: ShownNotice): Promise<void> {
  clearNotice(notice.id)
  try {
    await notice.undo?.()
  } catch {
    showNotice({ text: UNDO_FAILED })
  }
}

export function currentNotice(): ShownNotice | null {
  return shown
}

function watch(tell: () => void): () => void {
  watchers.add(tell)
  return () => {
    watchers.delete(tell)
  }
}

export function useNotice(): ShownNotice | null {
  return useSyncExternalStore(watch, currentNotice, currentNotice)
}

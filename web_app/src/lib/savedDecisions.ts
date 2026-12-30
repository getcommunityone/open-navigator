// Decisions and meetings (#5569) a reader saved (#5475). The list is kept on this device only, in local storage: nothing here is sent to the
// server, logged or counted. Reels, the Home cards, the decision lists and the saved list all read it through this file,
// so they never disagree.
import { useSyncExternalStore } from 'react'

export const SAVED_KEY = 'saved-decisions'
export const MAX_SAVED = 200
/** Where the saved list is shown. */
export const SAVED_PATH = '/settings?section=saved'
export const SAVED_NOTE = 'Saved on this device. No account needed.'

export interface SavedDecision {
  /** The decision's id (`event_decision_id`), or a meeting's own path (`meetings/82196`, with `?t=600` from a topic clip), see `savedPath`. */
  id: string
  /** The words the card showed, so the list draws without a request. */
  headline: string
  place: string
  /** The meeting's date as the card had it (ISO), or null. */
  date: string | null
  /** When it was saved, as an ISO time. */
  saved_at: string
}

export type SavedEntry = Omit<SavedDecision, 'saved_at'>

const NONE: SavedDecision[] = []
/** The list while the page is open, once the browser has refused storage. */
let kept: SavedDecision[] | null = null
/** The last read, so the same stored text gives the same list (a hook needs that to stay still). */
let last: { raw: string | null; list: SavedDecision[] } = { raw: null, list: NONE }
const watchers = new Set<() => void>()

const text = (v: unknown): v is string => typeof v === 'string'

function parse(raw: string | null): SavedDecision[] {
  if (!raw) return NONE
  try {
    const v: unknown = JSON.parse(raw)
    if (!Array.isArray(v)) return NONE
    return v
      .filter((d): d is SavedDecision => !!d && text(d.id) && d.id !== '' && text(d.headline) && text(d.place) && text(d.saved_at))
      .map((d) => ({ id: d.id, headline: d.headline, place: d.place, date: text(d.date) ? d.date : null, saved_at: d.saved_at }))
      .slice(0, MAX_SAVED)
  } catch {
    return NONE
  }
}

/** The saved decisions, newest first. */
export function listSaved(): SavedDecision[] {
  if (kept) return kept
  let raw: string | null = null
  try {
    raw = window.localStorage.getItem(SAVED_KEY)
  } catch {
    // No storage (a browser that refuses it, or no browser at all): nothing is saved.
  }
  if (raw !== last.raw) last = { raw, list: parse(raw) }
  return last.list
}

export function isSaved(id: string): boolean {
  return listSaved().some((d) => d.id === id)
}

/** Saves the decision, or takes it off the list when it is on it. Returns whether it is saved now. */
export function toggleSaved(entry: SavedEntry, now: Date = new Date()): boolean {
  const list = listSaved()
  const on = !list.some((d) => d.id === entry.id)
  keep(
    on
      ? [{ id: entry.id, headline: entry.headline, place: entry.place, date: entry.date, saved_at: now.toISOString() }, ...list].slice(0, MAX_SAVED)
      : list.filter((d) => d.id !== entry.id),
  )
  return on
}

/** Undo of a Remove (#5593): the entry goes back where it was, with the time it was first saved. */
export function restoreSaved(entry: SavedDecision, index: number): void {
  const list = listSaved()
  if (list.some((d) => d.id === entry.id)) return
  keep([...list.slice(0, index), entry, ...list.slice(index)].slice(0, MAX_SAVED))
}

/** False once the browser has refused storage: the list then lasts only while the page is open. */
export function savedOnDevice(): boolean {
  return kept === null
}

function keep(next: SavedDecision[]): void {
  try {
    window.localStorage.setItem(SAVED_KEY, JSON.stringify(next))
    kept = null
  } catch {
    // Storage refused: the list lasts while the page is open.
    kept = next
  }
  watchers.forEach((tell) => tell())
}

/** The id in one of our own decision links (`/decisions/:id`), or null. */
export function decisionIdFromUrl(url: string | null | undefined): string | null {
  const m = /^\/decisions\/([^/?#]+)/.exec(url ?? '')
  if (!m) return null
  try {
    return decodeURIComponent(m[1])
  } catch {
    return null
  }
}

/** What Save keeps for a meeting (#5569): its own page's path stands in for an id, so it sits in the same list. */
export function meetingEntryId(path: string): string {
  return path.replace(/^\/+/, '').replace(/[?#].*$/, '')
}

/** Our own page for a saved row: a meeting's (`meetings/82196`, `meetings/video/…`), else a decision's. */
export function savedPath(entry: Pick<SavedEntry, 'id'>): string {
  return /^meetings\/[^?#]+(\?t=\d+)?$/.test(entry.id) ? `/${entry.id}` : `/decisions/${encodeURIComponent(entry.id)}`
}

/** What Save keeps for a decision card: null when the card doesn't open one of our decision pages. */
export function cardEntry(card: { url?: string | null; h: string; juris: string; date?: string | null }): SavedEntry | null {
  const id = decisionIdFromUrl(card.url)
  return id ? { id, headline: card.h, place: card.juris, date: card.date ?? null } : null
}

function watch(tell: () => void): () => void {
  watchers.add(tell)
  // Another tab of the same browser changed the list.
  const other = (e: StorageEvent) => {
    if (e.key === null || e.key === SAVED_KEY) tell()
  }
  window.addEventListener('storage', other)
  return () => {
    watchers.delete(tell)
    window.removeEventListener('storage', other)
  }
}

/** The saved decisions, redrawn when the list changes on this page or in another tab. */
export function useSavedDecisions(): SavedDecision[] {
  return useSyncExternalStore(watch, listSaved, listSaved)
}

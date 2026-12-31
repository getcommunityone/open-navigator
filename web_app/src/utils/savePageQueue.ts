/** #2767: pure helpers for the "Save a page" queue on /admin/website-lookup. */
import type { SavePageMatchedPlace, SavePageProgress, SavePageTask } from '../api/websiteLookup'

/** "3 done · 1 skipped · 12 to do (of 16)". */
export function progressLabel(p: SavePageProgress): string {
  return `${p.done.toLocaleString()} done · ${p.skipped.toLocaleString()} skipped · ${p.todo.toLocaleString()} to do (of ${p.total.toLocaleString()})`
}

/** The task's page as a link the owner may open: only http(s) URLs, never javascript: or data: from the cache. */
export function safePageUrl(url: string | null | undefined): string | null {
  if (!url) return null
  try {
    const u = new URL(url)
    return u.protocol === 'http:' || u.protocol === 'https:' ? u.toString() : null
  } catch {
    return null
  }
}

/**
 * #5754: what a paste holds. Copying a page with Ctrl+A, Ctrl+C puts its links on the clipboard as HTML beside the plain
 * words, so the HTML is used when it has a link; copied source (view-source) is plain text and is kept as it is.
 */
export function pastedPage(html: string, text: string): string {
  if (/<html[\s>]|<!doctype/i.test(text)) return text
  return /<a\s[^>]*href/i.test(html) ? html : text
}

/** What a done task yielded, in plain words; null before it is saved. */
export function yieldLabel(t: Pick<SavePageTask, 'status' | 'links_found' | 'correct_url'>): string | null {
  if (t.status === 'done' && t.correct_url) return `Saved: the official website is ${t.correct_url}`
  if (t.status !== 'done' || t.links_found == null) return null
  return t.links_found === 1 ? 'Saved: 1 link found on the page.' : `Saved: ${t.links_found.toLocaleString()} links found on the page.`
}

/** The places a just-saved page's links name (#2767), in plain words; null when the match didn't run. */
export function matchedLabel(places: SavePageMatchedPlace[] | null | undefined, state: string | null): string | null {
  if (places == null) return null
  const where = state ? ` in ${state}` : ''
  if (places.length === 0) return `Its links name no city, town or county${where} we could match.`
  const n = places.length
  return `Its links name ${n.toLocaleString()} ${n === 1 ? 'place' : 'places'}${where}:`
}

/** The places the last save of a task named, kept by the page after the answer (#2767). */
export interface SavedPlaces {
  taskId: number
  places: SavePageMatchedPlace[] | null
}

/** The places to show for the task in view: the kept answer to its save, else what the view itself carries. */
export function placesFor(
  task: Pick<SavePageTask, 'task_id'> | null,
  saved: SavedPlaces | null,
  viewPlaces: SavePageMatchedPlace[] | null | undefined,
): SavePageMatchedPlace[] | null {
  if (!task) return null
  if (saved && saved.taskId === task.task_id) return saved.places
  return viewPlaces ?? null
}

/** Error text from an API failure: the app's error body carries `message`; FastAPI's own carries `detail`. */
export function apiErrorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown; message?: unknown } } } | undefined
  const data = e?.response?.data
  if (typeof data?.message === 'string') return data.message
  if (typeof data?.detail === 'string') return data.detail
  return e?.message ?? 'Something went wrong.'
}

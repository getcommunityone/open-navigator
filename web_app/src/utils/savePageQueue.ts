/** #2767: pure helpers for the "Save a page" queue on /admin/website-lookup. */
import type { SavePageProgress, SavePageTask } from '../api/websiteLookup'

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

/** What a done task yielded, in plain words; null before it is saved. */
export function yieldLabel(t: Pick<SavePageTask, 'status' | 'links_found'>): string | null {
  if (t.status !== 'done' || t.links_found == null) return null
  return t.links_found === 1 ? 'Saved: 1 link found on the page.' : `Saved: ${t.links_found.toLocaleString()} links found on the page.`
}

/** Error text from an API failure: the app's error body carries `message`; FastAPI's own carries `detail`. */
export function apiErrorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown; message?: unknown } } } | undefined
  const data = e?.response?.data
  if (typeof data?.message === 'string') return data.message
  if (typeof data?.detail === 'string') return data.detail
  return e?.message ?? 'Something went wrong.'
}

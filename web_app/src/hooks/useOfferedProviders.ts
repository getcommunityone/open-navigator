import { useEffect, useState } from 'react'
import api from '../lib/api'

/**
 * The sign-in methods this site can start (#4086), from `GET /api/auth/providers`: a provider whose client id or secret
 * isn't set here only answers 503, so its button is left out. One request per page load, shared by every sign-in screen.
 * Until the answer arrives, or if the request fails, every button shows as before (a missing one still says why on click).
 */
let pending: Promise<readonly string[] | null> | null = null

export function fetchOfferedProviders(): Promise<readonly string[] | null> {
  pending ??= api
    .get<{ providers?: string[] }>('/auth/providers')
    .then((r) => (Array.isArray(r.data?.providers) ? r.data.providers : null))
    .catch(() => null)
  return pending
}

/** For tests: forget the shared answer. */
export function resetOfferedProviders(): void {
  pending = null
}

/** `list` narrowed to the offered providers, in its own order; unchanged while the answer is unknown (`null`). */
export function offeredOnly<T>(list: readonly T[], offered: readonly string[] | null, id: (item: T) => string): T[] {
  return offered == null ? [...list] : list.filter((p) => offered.includes(id(p)))
}

export function useOfferedProviders<T>(list: readonly T[], id: (item: T) => string): T[] {
  const [offered, setOffered] = useState<readonly string[] | null>(null)
  useEffect(() => {
    let live = true
    void fetchOfferedProviders().then((p) => {
      if (live) setOffered(p)
    })
    return () => {
      live = false
    }
  }, [])
  return offeredOnly(list, offered, id)
}

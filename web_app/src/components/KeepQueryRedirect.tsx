import { Navigate, useLocation } from 'react-router-dom'

interface KeepQueryRedirectProps {
  to: string
  /** Query parameters to set on the new address, on top of the old link's own (#4211). */
  params?: Record<string, string>
  /** Old query names to carry over under a new name, when the new one is absent (`search` becomes `q`). */
  rename?: Record<string, string>
  /** A section of the new page to open on, used when the old link had none. */
  hash?: string
}

/** Sends an old address to the page's new one with its query string, so a saved link opens on the same place (#4146). */
export default function KeepQueryRedirect({ to, params, rename, hash }: KeepQueryRedirectProps) {
  const { search, hash: oldHash } = useLocation()
  const query = new URLSearchParams(search)
  for (const [from, into] of Object.entries(rename ?? {})) {
    const value = query.get(from)
    if (value !== null) {
      if (!query.has(into)) query.set(into, value)
      query.delete(from)
    }
  }
  for (const [key, value] of Object.entries(params ?? {})) query.set(key, value)
  const next = query.toString()
  return (
    <Navigate
      to={{ pathname: to, search: next ? `?${next}` : '', hash: oldHash || (hash ? `#${hash}` : '') }}
      replace
    />
  )
}

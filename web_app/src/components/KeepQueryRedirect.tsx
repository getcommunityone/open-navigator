import { Navigate, useLocation } from 'react-router-dom'

/** Sends an old address to the page's new one with its query string, so a saved link opens on the same place (#4146). */
export default function KeepQueryRedirect({ to }: { to: string }) {
  const { search, hash } = useLocation()
  return <Navigate to={{ pathname: to, search, hash }} replace />
}

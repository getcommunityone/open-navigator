// A signed-in reader with a town: Home opens on their feed, with the search in the header as on every other page (#5532).
// Anyone else gets the picture card with the question and the one search box. The header and Home read the same answer, so
// the page never has two search boxes, or none.
import { useAuth } from '../contexts/AuthContext'
import { useLocation as useSavedTown, type LocationData } from '../contexts/LocationContext'
import { ownTown } from '../utils/myTowns'

/** `token`: this browser holds a sign-in that is still being read, so the page is drawn for it from the start. */
export function homeOpensOnFeed(auth: { signedIn: boolean; loading: boolean; token: boolean }, saved: Partial<LocationData> | null): boolean {
  return (auth.signedIn || (auth.loading && auth.token)) && ownTown(saved) !== null
}

function hasToken(): boolean {
  try {
    return Boolean(localStorage.getItem('auth_token'))
  } catch {
    return false
  }
}

export function useHomeOpensOnFeed(): boolean {
  const { isAuthenticated, isLoading } = useAuth()
  const { location } = useSavedTown()
  return homeOpensOnFeed({ signedIn: isAuthenticated, loading: isLoading, token: isLoading && hasToken() }, location)
}

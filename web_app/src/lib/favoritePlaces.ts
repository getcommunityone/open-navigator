/**
 * A signed-in reader's favorite places (#2895): `GET`, `POST` and `DELETE /me/places` (`api/routes/favorite_places.py`).
 *
 * Up to 10 cities, oldest first. A place is saved by its jurisdiction id (the place page) or by the state and city the
 * header shows. Past 10 the server answers 422 "You can save up to 10 places." and the UI says the same. Nothing is
 * kept in the browser: signed out there are no favorites, and the list comes only from the server.
 * Docs: web_docs/docs/development/favorite-places.md.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from './api'

export const MAX_FAVORITE_PLACES = 10
export const FAVORITE_LIMIT_MESSAGE = 'You can save up to 10 places.'

export interface FavoritePlace {
  jurisdiction_id: string
  name: string
  state_code: string | null
  state: string | null
  created_at: string | null
}

export interface FavoritePlaces {
  places: FavoritePlace[]
  limit: number
}

/** What to save: a jurisdiction id, or the header's state and city. */
export type FavoriteTarget = { jurisdiction_id: string } | { state_code: string; city: string }

export const favoritePlacesKey = ['me', 'places'] as const

export async function fetchFavoritePlaces(): Promise<FavoritePlaces> {
  return (await api.get<FavoritePlaces>('/me/places')).data
}

export async function saveFavoritePlace(target: FavoriteTarget): Promise<FavoritePlace> {
  return (await api.post<FavoritePlace>('/me/places', target)).data
}

export async function removeFavoritePlace(jurisdictionId: string): Promise<void> {
  await api.delete(`/me/places/${encodeURIComponent(jurisdictionId)}`)
}

/** The message to show for a failed save: the server's limit message when it said so, else a plain retry line. */
export function saveErrorMessage(err: unknown): string {
  // The API client throws `{ response: { status, data: { detail } }, message }` for an error status.
  const res = (err as { response?: { status?: number; data?: { detail?: unknown } } } | null)?.response
  if (res?.status === 422 && res.data?.detail === FAVORITE_LIMIT_MESSAGE) return FAVORITE_LIMIT_MESSAGE
  return "That didn't save. Please try again."
}

/** Is `target` among `places`? By id, or by state and city name (case-insensitive) for the header's place. */
export function findFavorite(places: FavoritePlace[], target: FavoriteTarget | null): FavoritePlace | null {
  if (!target) return null
  if ('jurisdiction_id' in target) return places.find((p) => p.jurisdiction_id === target.jurisdiction_id) ?? null
  const city = target.city.trim().toLowerCase()
  const st = target.state_code.trim().toUpperCase()
  return places.find((p) => (p.state_code ?? '').toUpperCase() === st && p.name.trim().toLowerCase() === city) ?? null
}

export interface UseFavoritePlaces {
  /** The server's list, or null while unknown (signed out, loading, or an error). */
  places: FavoritePlace[] | null
  busy: boolean
  /** The last save or removal's error line, or null. */
  error: string | null
  save: (target: FavoriteTarget) => void
  remove: (jurisdictionId: string) => void
}

export function useFavoritePlaces(enabled: boolean): UseFavoritePlaces {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: favoritePlacesKey, queryFn: fetchFavoritePlaces, enabled, retry: false, staleTime: 30_000 })
  const add = useMutation({
    mutationFn: saveFavoritePlace,
    onSuccess: () => void qc.invalidateQueries({ queryKey: favoritePlacesKey }),
  })
  const del = useMutation({
    mutationFn: removeFavoritePlace,
    onSuccess: () => void qc.invalidateQueries({ queryKey: favoritePlacesKey }),
  })
  const failed = add.error ?? del.error
  return {
    places: enabled && q.data ? q.data.places : null,
    busy: add.isPending || del.isPending,
    error: failed ? saveErrorMessage(failed) : null,
    save: (target) => {
      del.reset()
      add.mutate(target)
    },
    remove: (id) => {
      add.reset()
      del.mutate(id)
    },
  }
}

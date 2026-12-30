// The reader's towns and which one is active (#5524). The list needs no request of its own: it is the saved town, the
// account's town and the follows the site already reads.
import { useMemo } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchPlace, type PlaceIdentity } from '../api/places'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import { accountTownId, placeFromAccount, rememberAccountTownId } from '../contexts/accountTown'
import { useAuth } from '../contexts/AuthContext'
import { savedNow, useLocation as useSavedTown, type LocationData } from '../contexts/LocationContext'
import { myTowns, ownTown, readerPlace, sameTown, townToLocation, type MyTown, type NamedTown } from '../utils/myTowns'

const HOUR = 60 * 60_000

/** The town kept with a signed-in reader's account, with its record's id when this browser knows it. */
export function useAccountTown(): LocationData | null {
  const { user, isAuthenticated } = useAuth()
  const place = isAuthenticated ? placeFromAccount(user) : null
  const town = ownTown(place)
  if (!place || !town) return null
  const id = accountTownId(town.stateCode, town.name)
  return id ? { ...place, jurisdiction_id: id } : place
}

export function useMyTowns(): { towns: MyTown[]; pending: boolean } {
  const { location } = useSavedTown()
  const account = useAccountTown()
  const reader = useReaderFollows()
  const key = JSON.stringify([location, account])
  // The account's town is made anew on each render; its words say when it changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const towns = useMemo(() => myTowns(location, account, reader.follows), [key, reader.follows])
  return { towns, pending: reader.pending }
}

/** The reader's own place (`readerPlace`): what My Town, Home and Reels open. `pending`: their follows may still name it. */
export function useReaderPlace(): { place: LocationData | null; pending: boolean } {
  const { location } = useSavedTown()
  const account = useAccountTown()
  const reader = useReaderFollows()
  const key = JSON.stringify([location, account])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const place = useMemo(() => readerPlace(location, account, reader.follows), [key, reader.follows])
  return { place, pending: reader.pending && ownTown(place) === null }
}

/** Is this place the reader's town? */
export function useIsActiveTown(place: { jurisdiction_id: string; name: string; state_code?: string | null }): boolean {
  const { place: mine } = useReaderPlace()
  return sameTown(ownTown(mine), { stateCode: place.state_code ?? '', name: place.name, id: place.jurisdiction_id })
}

/**
 * The saved form of one of the reader's towns, at once, and `settle` to call after saving it: it reads the town's county
 * from its record and adds it, but only while that town is still the active one. So the last town pressed always wins.
 */
export function useTownPick(): { locationOf: (town: MyTown) => LocationData; settle: (town: MyTown, saved: LocationData) => void } {
  const qc = useQueryClient()
  const { location, setLocation } = useSavedTown()
  const account = useAccountTown()
  const locationOf = (town: MyTown) => {
    // Leaving the account's town: its id is kept, so the list still opens the right one of two towns with one name.
    const now = ownTown(location), kept = ownTown(account)
    if (kept && !kept.id && now?.id && sameTown(now, kept)) rememberAccountTownId(kept.stateCode, kept.name, now.id)
    if (town.active && location) return location
    return townToLocation(town, account, qc.getQueryData<PlaceIdentity | null>(['place', town.id])?.county_name)
  }
  const settle = (town: MyTown, saved: LocationData) => {
    const id = town.id
    if (!id || saved.county) return
    // The town page reads its place under the same key, so opening the town asks once.
    void qc
      .fetchQuery({ queryKey: ['place', id], queryFn: () => fetchPlace({ jurisdictionId: id }), staleTime: HOUR })
      .then((place) => {
        if (place?.county_name && savedNow()?.jurisdiction_id === id) void setLocation({ ...saved, county: place.county_name })
      })
      .catch(() => undefined) // Its county is a detail; the town page itself says when a record can't be read.
  }
  return { locationOf, settle }
}

/** Make one of the reader's towns the active one in this browser. The town kept with the account stays (#5514). */
export function useSwitchTown(): (town: MyTown) => void {
  const { setLocation } = useSavedTown()
  const { locationOf, settle } = useTownPick()
  return (town) => {
    if (town.active) return
    const loc = locationOf(town)
    void setLocation(loc)
    settle(town, loc)
  }
}

/** The town with its record's id, looked up by name when it has none: the same request Home makes for it. */
function useTownRecord(town: NamedTown | null): { town: { id: string; label: string }[]; pending: boolean; failed: boolean } {
  const asked = town !== null && !town.id
  const record = useQuery({
    queryKey: ['place', 'by-name', town?.stateCode, town?.name],
    queryFn: () => fetchPlace({ state: town!.stateCode, city: town!.name }),
    enabled: asked,
    staleTime: HOUR,
    retry: 1,
  })
  const id = town?.id ?? record.data?.jurisdiction_id
  return { town: town && id ? [{ id, label: `${town.name}, ${town.stateCode}` }] : [], pending: asked && record.isPending, failed: asked && record.isError }
}

/** The reader's one town, by its record: with the follows, what Reels plays and Home lists. */
export function useOwnTowns(): { towns: { id: string; label: string }[]; pending: boolean; failed: boolean } {
  const { place, pending } = useReaderPlace()
  // Owner, 2026-12-29: one selected town at a time.
  const a = useTownRecord(ownTown(place))
  const found = a.town
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const towns = useMemo(() => found, [JSON.stringify(found)])
  return { towns, pending: pending || a.pending, failed: a.failed }
}

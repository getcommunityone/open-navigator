// The reader's towns and which one is active (#5524). Signed out, or with one town, nothing is asked of the server.
import { useCallback, useMemo } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchPlace } from '../api/places'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import { placeFromAccount } from '../contexts/accountTown'
import { useAuth } from '../contexts/AuthContext'
import { useLocation as useSavedTown, type LocationData } from '../contexts/LocationContext'
import { isTownId, myTowns, ownTown, placeLocation, sameTown, type MyTown, type NamedTown } from '../utils/myTowns'

const HOUR = 60 * 60_000

/** The town with its record's id, looked up by name when the saved place has none: the same request Home makes for it. */
function useTownRecord(town: NamedTown | null, wanted: boolean) {
  const asked = wanted && town !== null && !town.id
  const record = useQuery({
    queryKey: ['place', 'by-name', town?.stateCode, town?.name],
    queryFn: () => fetchPlace({ state: town!.stateCode, city: town!.name }),
    enabled: asked,
    staleTime: HOUR,
    retry: 1,
  })
  const id = town?.id ?? record.data?.jurisdiction_id
  return { town: town && id ? { ...town, id } : null, pending: asked && record.isPending, failed: asked && record.isError }
}

export interface OwnTowns {
  /** The town this browser is set to. */
  active: NamedTown | null
  /** The town kept with the account, when it is another one. */
  account: NamedTown | null
  pending: boolean
  failed: boolean
}

/** The active town and the account's, each with its id. `wanted` false asks nothing: a town with no id is then left out. */
export function useOwnTowns(wanted = true): OwnTowns {
  const { location } = useSavedTown()
  const { user, isAuthenticated } = useAuth()
  const active = ownTown(location)
  const kept = isAuthenticated ? ownTown(placeFromAccount(user)) : null
  const a = useTownRecord(active, wanted)
  const b = useTownRecord(sameTown(active, kept) ? null : kept, wanted)
  return { active: a.town, account: b.town, pending: a.pending || b.pending, failed: a.failed || b.failed }
}

export function useMyTowns(): { towns: MyTown[]; pending: boolean } {
  const { location } = useSavedTown()
  const { user, isAuthenticated } = useAuth()
  const reader = useReaderFollows()
  const kept = isAuthenticated ? ownTown(placeFromAccount(user)) : null
  const active = ownTown(location)
  // One town needs no list, so its id isn't looked up for it.
  const several =
    reader.follows.some((f) => f.target_type === 'place' && isTownId(f.target_id)) || (active !== null && kept !== null && !sameTown(active, kept))
  const own = useOwnTowns(several)
  const towns = useMemo(
    () => myTowns(own.active, own.account ?? (kept && sameTown(own.active, kept) ? own.active : null), reader.follows),
    // The towns themselves are made anew on each render; their ids and names say when they change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [own.active?.id, own.active?.name, own.account?.id, own.account?.name, kept?.name, reader.follows],
  )
  return { towns, pending: reader.pending || own.pending }
}

/** Is this place the active town? */
export function useIsActiveTown(place: { jurisdiction_id: string; name: string; state_code?: string | null }): boolean {
  const { location } = useSavedTown()
  return sameTown(ownTown(location), { stateCode: place.state_code ?? '', name: place.name, id: place.jurisdiction_id })
}

/** The saved form of one of the reader's towns. It throws when the record can't be read. */
export function useTownLocation(): (id: string) => Promise<LocationData> {
  const qc = useQueryClient()
  return useCallback(
    async (id: string) => {
      // The town page reads its place under the same key, so opening the town asks once.
      const place = await qc.fetchQuery({ queryKey: ['place', id], queryFn: () => fetchPlace({ jurisdictionId: id }), staleTime: HOUR })
      const loc = place && placeLocation(place)
      if (!loc) throw new Error('no record of this town')
      return loc
    },
    [qc],
  )
}

/** Make one of the reader's towns the active one in this browser. The town kept with the account stays (#5514). */
export function useSwitchTown(): (id: string) => Promise<void> {
  const { setLocation } = useSavedTown()
  const read = useTownLocation()
  return useCallback(async (id: string) => void (await setLocation(await read(id))), [read, setLocation])
}

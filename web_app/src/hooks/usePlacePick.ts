import { useCallback } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useLocation as useLocationContext, type LocationData } from '../contexts/LocationContext'
import { placePickRemounts, searchAfterPick } from '../utils/headerPlace'
import { townPickPath } from '../utils/townPaths'
import { markPlacePicked } from './useStickyPlace'

/** Fired on a place pick (#1191); the home page resets its City / State / National level on it. */
export const PLACE_PICKED_EVENT = 'open-navigator:place-picked'
/** History-state key on the navigation a pick makes; `Layout` remounts the routed page when it sees a new one. */
export const PLACE_PICK_STATE = 'placePickedAt'

/**
 * Apply a place picked in the location dialog (#1191), from the header or the home page: save it, write it into the
 * address (`?state=&city=`; cleared on home, where the saved location is the scope) and tell listeners.
 */
export function usePlacePick(): (loc: LocationData) => void {
  const { setLocation } = useLocationContext()
  const navigate = useNavigate()
  const routerLocation = useLocation()
  return useCallback(
    (loc: LocationData) => {
      // #5514: a place picked here is the person's town, so a signed-in person's account keeps it.
      setLocation(loc, { withAccount: true })
      // #2426: entries from before this pick keep the picked place when reached with Back.
      markPlacePicked()
      // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=; StoryRoute moves the picked ?state= into the path.
      const here = queryFormLocation(routerLocation.pathname, routerLocation.search)
      // #4561, #4619: on a town's page or its weekly edition the pick opens the picked town, on the same tab (or its
      // latest edition). Those pages read only their id, so a ?state=&city= in the address would leave the reader on the old town.
      const townPage = townPickPath(here.pathname, loc)
      if (townPage) {
        navigate(townPage, { state: { [PLACE_PICK_STATE]: Date.now() } })
        window.dispatchEvent(new CustomEvent(PLACE_PICKED_EVENT, { detail: loc }))
        return
      }
      const before = here.search
      const next = searchAfterPick(here.pathname, before, loc)
      if (next.toString() !== before.toString()) {
        const qs = next.toString()
        const home = !placePickRemounts(here.pathname)
        // Off home, the navigation carries a pick marker; Layout remounts the page once this URL has committed
        // (never before it), and only when the scope in the address actually changed. Home stays mounted (#1511).
        navigate(`${here.pathname}${qs ? `?${qs}` : ''}${routerLocation.hash}`, {
          replace: routerLocation.pathname === '/',
          state: home ? routerLocation.state : { [PLACE_PICK_STATE]: Date.now() },
        })
      }
      window.dispatchEvent(new CustomEvent(PLACE_PICKED_EVENT, { detail: loc }))
    },
    [setLocation, navigate, routerLocation.pathname, routerLocation.search, routerLocation.hash],
  )
}

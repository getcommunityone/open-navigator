import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { PLACE_PICK_STATE } from '../hooks/usePlacePick'
import { nationalPathFromTown, phonePlaceState, placePickRemounts, searchForScope, type HeaderPlace } from '../utils/headerPlace'
import { PlaceScopeToggle } from './PlaceScopeToggle'

/**
 * The place/National toggle wired to the router and the saved location (#1331); the picker is the header's. `pagePlace`
 * is the town a town page or its weekly edition is about, which the toggle names over the saved town (#4576).
 */
export default function HeaderPlaceScope({ onPickPlace, pagePlace = null }: { onPickPlace: () => void; pagePlace?: HeaderPlace | null }) {
  const routerLocation = useLocation()
  const navigate = useNavigate()
  const { location: saved } = useLocationContext()
  // The place just left for National, kept for this visit only (never saved): one tap back works after a deep link with
  // nothing saved, and returns to the place the page had, not a different saved town.
  const [back, setBack] = useState<{ state: string; city: string | null } | null>(null)
  const town = back ?? saved
  // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=; StoryRoute moves a new ?state= back into the path.
  const here = queryFormLocation(routerLocation.pathname, routerLocation.search)
  const search = here.search
  const state = phonePlaceState(here.pathname, search, town, pagePlace)
  // A pick changes the saved place; the place left for National is no longer the one to return to.
  useEffect(() => setBack(null), [saved])

  const toggle = (target: 'place' | 'national') => {
    if (target === 'national' && pagePlace) {
      setBack({ state: pagePlace.stateCode, city: pagePlace.city })
      navigate(nationalPathFromTown(pagePlace))
      return
    }
    if (target === 'national') {
      const st = (search.get('state') ?? '').trim().toUpperCase()
      if (st) setBack({ state: st, city: (search.get('city') ?? '').trim() || null })
    }
    const next = searchForScope(here.pathname, search, target, town)
    if (next.toString() === search.toString()) return
    const qs = next.toString()
    const home = !placePickRemounts(here.pathname)
    // Home stays mounted and zooms its map to the new place (#1550). Elsewhere, Layout remounts once this URL commits so
    // label and data move together.
    navigate(`${here.pathname}${qs ? `?${qs}` : ''}${routerLocation.hash}`, {
      replace: home,
      state: home ? routerLocation.state : { [PLACE_PICK_STATE]: Date.now() },
    })
  }

  return <PlaceScopeToggle state={state} onPickPlace={onPickPlace} onSwitch={toggle} />
}

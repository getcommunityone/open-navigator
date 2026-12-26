import { useLocation } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { headerPlace, homeDrilledPlace, type HeaderPlace } from '../utils/headerPlace'
import { PlaceScopeToggle, type SectionNav } from './PlaceScopeToggle'

/**
 * The Your Town / National links wired to the address and the saved location (#1331, #5385); the picker is the header's.
 * `pagePlace` is the town a town page or its weekly edition is about, which is named over the saved town (#4576).
 */
export default function HeaderPlaceScope({ onPickPlace, pagePlace = null, nav }: { onPickPlace: () => void; pagePlace?: HeaderPlace | null; nav: SectionNav }) {
  const routerLocation = useLocation()
  const { location: saved } = useLocationContext()
  // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=.
  const here = queryFormLocation(routerLocation.pathname, routerLocation.search)
  const drilled = here.pathname === '/' ? homeDrilledPlace(here.search, saved) : null
  return <PlaceScopeToggle town={pagePlace ?? drilled ?? headerPlace(here.search, saved)} onPickPlace={onPickPlace} nav={nav} />
}

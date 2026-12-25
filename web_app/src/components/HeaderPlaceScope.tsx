import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { headerModes, type HeaderPlace } from '../utils/headerPlace'
import { PlaceScopeToggle, type SectionNav } from './PlaceScopeToggle'

/**
 * The Your Town / National switch wired to the address and the saved location (#1331, #5205); the picker is the header's.
 * `pagePlace` is the town a town page or its weekly edition is about, which the switch names over the saved town (#4576).
 */
export default function HeaderPlaceScope({ onPickPlace, pagePlace = null, nav }: { onPickPlace: () => void; pagePlace?: HeaderPlace | null; nav: SectionNav }) {
  const routerLocation = useLocation()
  const { location: saved } = useLocationContext()
  // The last town page seen, kept for this visit only (never saved): after a deep link with nothing saved, Your Town
  // still leads back to it from National.
  const [seen, setSeen] = useState<HeaderPlace | null>(null)
  // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=.
  const here = queryFormLocation(routerLocation.pathname, routerLocation.search)
  const asked = headerModes(here.pathname, here.search, saved, pagePlace)
  const modes = asked.active === 'place' ? asked : { ...asked, town: seen ?? asked.town }
  const stateCode = modes.active === 'place' ? modes.town?.stateCode : undefined
  const city = modes.active === 'place' ? modes.town?.city : undefined
  // A pick changes the saved place; the town seen before it is no longer the one to return to.
  useEffect(() => setSeen(null), [saved])
  useEffect(() => {
    if (stateCode && city) setSeen({ stateCode, city })
  }, [stateCode, city])

  return <PlaceScopeToggle modes={modes} onPickPlace={onPickPlace} nav={nav} />
}

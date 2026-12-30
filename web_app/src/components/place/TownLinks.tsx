// The small links beside Save under a town's photo (#5595): this county on the map, another town's page and, signed in, the towns
// and topics the reader follows.
import { Link } from 'react-router-dom'
import type { PlaceIdentity } from '../../api/places'
import { useAuth } from '../../contexts/AuthContext'
import { townMapHref } from '../../utils/dataExplorerPaths'

const LINK = 'inline-flex min-h-[44px] items-center px-1.5 text-sm font-semibold text-teal-900 underline underline-offset-2 hover:text-teal-700'

export default function TownLinks({ place }: { place: Pick<PlaceIdentity, 'state_code' | 'county_geoid'> }) {
  const { isAuthenticated } = useAuth()
  return (
    <>
      <Link to={townMapHref(place)} className={`${LINK} max-sm:-order-1`} data-testid="town-map-link">Map</Link>
      <Link to="/your-town?find=1" className={`${LINK} max-sm:order-1`} data-testid="find-another-town">Find another town</Link>
      {isAuthenticated && <Link to="/alerts" className={`${LINK} max-sm:order-1`} data-testid="manage-follows">Manage towns and topics</Link>}
    </>
  )
}

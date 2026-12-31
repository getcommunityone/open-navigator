// The links under Save in a town's menu (#5595, #5790): this county on the map, another town's page and, signed in, the towns
// and topics the reader follows.
import { Link } from 'react-router-dom'
import type { PlaceIdentity } from '../../api/places'
import { useAuth } from '../../contexts/AuthContext'
import { townMapHref } from '../../utils/dataExplorerPaths'

const LINK = 'flex min-h-[44px] items-center rounded-md px-3 text-[15px] font-semibold text-gray-800 hover:bg-gray-100'

export default function TownLinks({ place }: { place: Pick<PlaceIdentity, 'state_code' | 'county_geoid'> }) {
  const { isAuthenticated } = useAuth()
  return (
    <>
      <Link to={townMapHref(place)} className={LINK} data-testid="town-map-link">Map</Link>
      <Link to="/your-town?find=1" className={LINK} data-testid="find-another-town">Find another town</Link>
      {isAuthenticated && <Link to="/alerts" className={LINK} data-testid="manage-follows">Manage towns and topics</Link>}
    </>
  )
}

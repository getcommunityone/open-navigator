import { Link } from 'react-router-dom'
import FollowTargetButton from '../FollowTargetButton'
import type { PlaceIdentity } from '../../api/places'

/**
 * What a town page ends in when its action is to follow the town (#4204): the Our Town Weekly signup on the front page, and
 * the follow on Meetings and Show me my money. Both are the existing follow. Following a place is what brings its weekly
 * email, on Mondays, so there is no second list to join and no address box of its own.
 */
export default function TownFollow({ place, kind }: { place: PlaceIdentity; kind: 'weekly' | 'follow' }) {
  const weekly = `/this-week/${encodeURIComponent(place.jurisdiction_id)}`
  return (
    <section className="mt-12 border-t-2 border-gray-900 pt-6" aria-labelledby="town-follow-heading" data-testid={`town-${kind}`}>
      <h2 id="town-follow-heading" className="mb-3 text-2xl font-bold text-gray-900">
        {kind === 'weekly' ? 'Our Town Weekly' : `Keep up with ${place.name}`}
      </h2>
      {kind === 'weekly' && <p className="-mt-2 mb-4 text-gray-700">Get {place.name} in your inbox every Monday. Follow the town to sign up.</p>}
      <FollowTargetButton targetType="place" targetId={place.jurisdiction_id} name={place.name} showCount={false} />
      {kind === 'weekly' && (
        <p className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm font-semibold">
          <Link to={weekly} className="text-teal-800 underline">
            Read the latest edition
          </Link>
          <Link to={`${weekly}/archive`} className="text-teal-800 underline">
            View previous editions
          </Link>
        </p>
      )}
    </section>
  )
}

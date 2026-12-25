import { Link } from 'react-router-dom'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { townPath } from '../../utils/townPaths'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import LocalEventList, { LocalEventSource } from '../place/LocalEventList'
import { useSitePlace } from './TopicSiteTown'

/** Things to do (#5264): the town's own Events list, from the same request as its Events tab. */
export default function TopicSiteEvents({ stateCode, city }: { stateCode: string; city: string }) {
  const placeQ = useSitePlace(stateCode, city)
  const place = placeQ.data
  const q = usePlaceEvents(place?.jurisdiction_id)
  if (placeQ.isError || q.isError) return <div className="mt-8"><LoadError what="events" onRetry={() => void (placeQ.isError ? placeQ : q).refetch()} /></div>
  if (placeQ.isSuccess && !place) return <p className="mt-8 text-base text-gray-700">We have no page for {city}. Try another town.</p>
  if (!place || q.isPending) return <div className="mt-8"><PanelSkeleton what="events" minHeight={240} /></div>
  const events = q.data?.events ?? []
  return (
    <div className="mt-8" data-testid="topic-site-events">
      {events.length === 0 ? (
        <p className="text-base text-gray-700">We have no upcoming events for {place.name} yet.</p>
      ) : (
        <>
          <LocalEventList events={events} filters />
          <LocalEventSource events={events} />
        </>
      )}
      <p className="mt-6">
        <Link to={townPath(place.jurisdiction_id, 'events')} className="font-semibold text-teal-800 underline underline-offset-2">Events and licenses in {place.name}</Link>
      </p>
    </div>
  )
}

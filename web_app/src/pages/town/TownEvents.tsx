// The Events tab of Your town (#4223): things to go to, from their hosts' own calendars. Public meetings stay under Meetings.
import { Link } from 'react-router-dom'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import LocalEventList, { LocalEventSource } from '../../components/place/LocalEventList'
import { ResidentMoneyPrograms } from '../../components/place/ResidentMoneyPrograms'
import TownFollow from '../../components/place/TownFollow'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'

export default function TownEvents() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlaceEvents(place.jurisdiction_id)
  useDocumentTitle(`Events: ${townLabel(place)}`)
  return (
    <div data-testid="town-events">
      <h1 className="text-3xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>Events in {place.name}</h1>
      <p className="mt-2 text-gray-700">
        Looking for council and board meetings?{' '}
        <Link to={townPath(place.jurisdiction_id, 'meetings')} className="font-semibold text-teal-800 underline">
          See Meetings
        </Link>
      </p>
      {isPending && <PanelSkeleton what="events" minHeight={240} />}
      {isError && <LoadError what="events" onRetry={() => void refetch()} />}
      {data && data.events.length === 0 && (
        <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-events">
          We have no upcoming events for {place.name} yet. We read only a few calendars so far.
        </p>
      )}
      {data && data.events.length > 0 && (
        <div className="mt-4">
          <LocalEventList events={data.events} filters />
          <LocalEventSource events={data.events} />
        </div>
      )}
      <ResidentMoneyPrograms jurisdictionId={place.jurisdiction_id} placeName={place.name} mode="entertainment" />
      <TownFollow place={place} kind="follow" />
    </div>
  )
}

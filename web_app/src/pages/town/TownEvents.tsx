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
import SectionHero from './SectionHero'
import { townLabel, useTown } from './TownLayout'

export default function TownEvents() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlaceEvents(place.jurisdiction_id)
  useDocumentTitle(`Events: ${townLabel(place)}`)
  const lead = data?.events[0]
  return (
    <div data-testid="town-events">
      <h1 className="text-3xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>Events in {place.name}</h1>
      <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
        <div className="min-w-0">
          {lead ? (
            <SectionHero
              picture="events"
              kicker="Featured event"
              title={lead.title}
              meta={[lead.event_date, lead.host_name].filter(Boolean).join(' · ') || null}
              externalHref={lead.source_url}
              actionLabel={lead.source_url ? 'Event details' : undefined}
              testId="events-hero"
            />
          ) : (
            <SectionHero
              picture="events"
              kicker="Local events"
              title={`Events in ${place.name}`}
              meta="Community events from local host calendars."
              testId="events-hero"
            />
          )}
          <div className="mt-6">
            {isPending && <PanelSkeleton what="events" minHeight={240} />}
            {isError && <LoadError what="events" onRetry={() => void refetch()} />}
            {data && data.events.length === 0 && (
              <p className="rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-events">
                We have no upcoming local events (shows, festivals, city or nonprofit calendars) for {place.name} yet.
                We have noted this gap so we can add local calendars here. Public meetings are listed separately under Meetings.
              </p>
            )}
            {data && data.events.length > 0 && (
              <LocalEventList events={data.events} filters />
            )}
          </div>
          <ResidentMoneyPrograms jurisdictionId={place.jurisdiction_id} placeName={place.name} mode="entertainment" />
        </div>
        <aside className="min-w-0 space-y-4">
          <div className="rounded-xl border border-gray-200 bg-white p-5">
            <p className="text-sm text-gray-700">
              Looking for council and board meetings?{' '}
              <Link to={townPath(place.jurisdiction_id, 'meetings')} className="font-semibold text-teal-800 underline">
                See Meetings
              </Link>
            </p>
            {data && data.events.length > 0 && (
              <div className="mt-3 border-t border-gray-100 pt-3">
                <LocalEventSource events={data.events} />
              </div>
            )}
          </div>
          <TownFollow place={place} kind="follow" />
        </aside>
      </div>
    </div>
  )
}

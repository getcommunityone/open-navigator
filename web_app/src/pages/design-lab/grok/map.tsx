import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaces, fetchTopicStates } from '../../../api/topics'
import { formatCount } from './format'
import { AddressSearch, LabFrame, TakePart, TopicPills } from './Chrome'
import LabStanceMap from './LabStanceMap'
import PlaceExplorer from './PlaceExplorer'
import { useLabPlace } from './place'
import { MeetingsBlock } from './StoryBlocks'
import { isMeetingTopic, pillById } from './topics'
import { useCivicStories } from './useCivicStories'

function LocationCards() {
  const place = useLabPlace()
  const picked = pillById(place.topic)
  const topicId = isMeetingTopic(picked) ? picked.topicId : 100001
  const states = useQuery({
    queryKey: ['lab-grok', 'cards', topicId],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 1 }),
    staleTime: 5 * 60_000,
  })
  const places = useQuery({
    queryKey: ['lab-grok', 'places', topicId, place.stateCode],
    enabled: Boolean(place.stateCode),
    queryFn: () => fetchTopicPlaces(topicId, place.stateCode!),
    staleTime: 5 * 60_000,
  })
  if (!place.stateCode) {
    const rows = [...(states.data?.states ?? [])].sort((a, b) => b.meetings - a.meetings).slice(0, 8)
    return (
      <ul className="grid gap-3 sm:grid-cols-2">
        {states.isPending && <li>Loading places…</li>}
        {rows.map((row) => (
          <li key={row.state_code}>
            <button
              type="button"
              className="h-full w-full rounded-2xl border border-stone-200 bg-white p-4 text-left shadow-sm"
              onClick={() => place.setPlace(row.state_code, null)}
            >
              <p className="font-display text-xl">{row.state || row.state_code}</p>
              <p className="mt-1 text-sm font-semibold">{formatCount(row.meetings)} meetings</p>
              <p className="text-sm text-stone-700">Scope: {row.state || row.state_code}</p>
            </button>
          </li>
        ))}
      </ul>
    )
  }
  const rows = [...(places.data?.by_place ?? [])].sort((a, b) => b.meetings - a.meetings).slice(0, 8)
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {places.isPending && <li>Loading places in {place.stateName}…</li>}
      {!places.isPending && rows.length === 0 && <li className="text-sm text-stone-700">No mapped governments for this topic in {place.stateName}.</li>}
      {rows.map((row) => (
        <li key={row.jurisdiction_id}>
          <button
            type="button"
            className="h-full w-full rounded-2xl border border-stone-200 bg-white p-4 text-left shadow-sm"
            onClick={() => row.jurisdiction_name && place.setPlace(place.stateCode, row.jurisdiction_name)}
          >
            <p className="font-display text-xl">{row.jurisdiction_name || 'Government'}</p>
            <p className="mt-1 text-sm font-semibold">{formatCount(row.meetings)} meetings</p>
            <p className="text-sm text-stone-700">Scope: {row.jurisdiction_name || 'This government'}, {place.stateName}</p>
          </button>
        </li>
      ))}
    </ul>
  )
}

export default function MapConcept() {
  const place = useLabPlace()
  const { stateName } = useCivicStories(place.stateCode, place.city)
  const numbers = place.view === 'numbers'
  return (
    <LabFrame concept="map">
      <section className="border-b border-stone-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-4">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-xs uppercase tracking-wide text-primary-700">A map of your place</p>
              <h1 className="mt-1 font-display text-4xl">Start with the map</h1>
            </div>
            <div className="min-w-[16rem] flex-1 md:max-w-md">
              <AddressSearch id="map-address" />
            </div>
          </div>
          <div id="explore" className="mt-4 flex flex-wrap gap-2" role="tablist" aria-label="Map view">
            <button
              type="button"
              role="tab"
              aria-selected={!numbers}
              className={`h-11 rounded-full px-4 text-sm font-semibold ${numbers ? 'border border-stone-300 bg-white' : 'bg-primary-700 text-white'}`}
              onClick={() => place.patch({ view: null })}
            >
              What’s being decided
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={numbers}
              className={`h-11 rounded-full px-4 text-sm font-semibold ${numbers ? 'bg-primary-700 text-white' : 'border border-stone-300 bg-white'}`}
              onClick={() => place.patch({ view: 'numbers' })}
            >
              Facts about my place
            </button>
          </div>
        </div>
      </section>
      {numbers ? (
        <section className="mx-auto mt-6 max-w-6xl px-4" aria-label="Facts about my place">
          <PlaceExplorer />
        </section>
      ) : (
        <>
          <div className="mx-auto mt-6 max-w-6xl px-4">
            <TopicPills />
          </div>
          <LabStanceMap concept="map" />
          <section aria-labelledby="places-title" className="mx-auto mt-10 max-w-6xl px-4">
            <h2 id="places-title" className="font-display text-3xl">
              Places
            </h2>
            <p className="mt-1 text-sm font-semibold text-stone-800">
              Scope: {place.stateName ?? 'National'}
              {place.city ? `. Counted for all of ${place.stateName}, not only ${place.city}.` : ''}
            </p>
            <div className="mt-4">
              <LocationCards />
            </div>
          </section>
          <MeetingsBlock stateName={stateName} />
          <TakePart />
        </>
      )}
    </LabFrame>
  )
}

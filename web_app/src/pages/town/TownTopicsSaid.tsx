// What was said in this town's own meetings, topic by topic (#5248): the newest passage for each live topic, at the end of
// the front page. Reuses TownTopicMoments. Topics are asked for a few at a time, once the reader is near.
import { useEffect, useRef, useState } from 'react'
import { useQueries } from '@tanstack/react-query'
import { fetchTopicPlaceMeetings } from '../../api/topics'
import type { PlaceIdentity } from '../../api/places'
import { useInViewOnce } from '../../components/matrix/hooks'
import { useTopicStories } from '../../hooks/useTopicStories'
import { liveTopicRefs, ownRows } from '../../utils/townTopicMoments'
import { TopicMomentsBody } from './TownTopicMoments'

const BATCH = 8
/** Keep asking until this many topics have something to show, or the topics run out. */
const ENOUGH = 4
/** As TownTopicMoments asks, so a minutes and agenda pair of one meeting folds into one row. */
const FETCH_LIMIT = 10

export default function TownTopicsSaid({
  place,
}: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name' | 'state_code' | 'jurisdiction_type'>
}) {
  const ref = useRef<HTMLDivElement>(null)
  const near = useInViewOnce(ref, 0, '600px')
  const { live, stories } = useTopicStories()
  const topics = liveTopicRefs(live, stories)
  const [asked, setAsked] = useState(BATCH)
  const state = place.state_code ?? ''
  const batch = topics.slice(0, asked)
  const results = useQueries({
    queries: batch.map((t) => ({
      queryKey: ['town', 'topic-moments', t.topicId, place.jurisdiction_id, 'with-docs'],
      queryFn: () => fetchTopicPlaceMeetings(t.topicId, state, [place.jurisdiction_id], FETCH_LIMIT, true),
      enabled: near && state.length === 2,
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  const said = batch.flatMap((topic, i) => {
    const data = results[i]?.data
    return data && ownRows(data, place.jurisdiction_id).length > 0 ? [{ topic, data }] : []
  })
  const settled = near && batch.length > 0 && results.every((r) => r.isSuccess || r.isError)
  const failed = results.filter((r) => r.isError || r.data?.available === false).length
  const more = asked < topics.length
  // Stop when a whole batch failed: the server is having trouble, and more requests won't help.
  const keepGoing = settled && more && said.length < ENOUGH && failed < batch.length
  useEffect(() => {
    if (keepGoing) setAsked((n) => n + BATCH)
  }, [keepGoing])

  return (
    <div ref={ref}>
      {(said.length > 0 || (settled && failed > 0 && !keepGoing)) && (
        <section className="mt-10 border-t-2 border-gray-900 pt-5" aria-labelledby="town-topics-said" data-testid="town-topics-said">
          <h2 id="town-topics-said" className="text-xl font-bold text-gray-900">
            Said in {place.name}’s meetings, topic by topic
          </h2>
          {said.length > 0 && (
            <div className="mt-4 grid gap-x-8 gap-y-6 md:grid-cols-2">
              {said.map(({ topic, data }) => (
                <TopicMomentsBody key={topic.slug} data={data} place={place} topic={topic} compact />
              ))}
            </div>
          )}
          {settled && failed > 0 && (
            <p className="mt-4 text-sm text-gray-700" role="status">
              {said.length > 0 ? 'Some topics' : 'The topics'} could not be loaded right now.
            </p>
          )}
          {settled && more && !keepGoing && failed < batch.length && (
            <button
              type="button"
              onClick={() => setAsked((n) => n + BATCH)}
              className="mt-5 rounded-full border border-gray-400 bg-white px-5 py-2 font-semibold text-gray-900 hover:bg-gray-50"
            >
              Look for more topics
            </button>
          )}
        </section>
      )}
    </div>
  )
}

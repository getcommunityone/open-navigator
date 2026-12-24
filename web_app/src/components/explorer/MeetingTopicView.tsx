import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../api/topics'
import { fetchQuestionReadings } from '../../api/questionReadings'
import HomeStoryMap from '../home/HomeStoryMap'
import { buildTopicMapProps } from '../home/topicMapProps'
import MapDrillBar from '../stance/MapDrillBar'
import { useQuestionReads } from '../../hooks/useQuestionReads'
import { useMapDrill } from '../../hooks/useMapDrill'
import { topicPositions } from '../../utils/topicPositions'
import { storyHref } from '../../utils/storyPath'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import type { MeetingTopic } from '../../utils/meetingTopics'
import MeetingFigures from './MeetingFigures'

const NO_QUOTES = new Map()

/** The explorer's meeting map (#5286): the home page's topic map, with its question menu, hover quotes and recording. */
export default function MeetingTopicView({ topic }: { topic: MeetingTopic }) {
  const [sp, setSp] = useSearchParams()
  const drill = useMapDrill()
  const mapState = drill.state
  const reads = useQuestionReads({ topic: topic.slug, subject: topic.subject, mapState, sp, setSp })
  // The topic's numeric id, which the state shapes are asked by.
  const idQ = useQuery({
    queryKey: ['meeting-topic-questions', topic.slug],
    queryFn: () => fetchQuestionReadings(topic.slug, { window: 'all' }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const topicId = idQ.data?.topic_id ?? null
  const states = useQuery({
    queryKey: ['topic-story', topicId, 'states', 0],
    queryFn: () => fetchTopicStates(topicId as number, { quotes_per_state: 0 }),
    enabled: topicId != null,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const facts = useQuery({
    queryKey: ['meeting-topic-facts', topic.slug, mapState ?? ''],
    queryFn: () => fetchTopicCaptionFacts(topic.slug, mapState ?? undefined),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const positions = useMemo(() => topicPositions(topic.slug), [topic.slug])

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <h2 className="text-lg font-semibold text-slate-900">In a meeting: {topic.label}</h2>
      <p className="text-xs text-slate-600">{NEUTRAL_LINE}</p>
      <MeetingFigures cameUp={facts.data?.meetings} totals={reads.totals} oneQuestion={reads.positionReading.proposition != null} />
      <div className="rounded-lg border border-slate-200 bg-white p-2 shadow-sm">
        {states.isError || idQ.isError ? (
          <p className="p-4 text-sm text-slate-600">The map could not be loaded right now.</p>
        ) : topicId == null ? (
          <p className="p-4 text-sm text-slate-600">Loading the map…</p>
        ) : (
          <HomeStoryMap
            key={topic.slug}
            topicId={topicId}
            mapState={mapState}
            onMapState={drill.open}
            bar={mapState ? <MapDrillBar county stateCode={mapState} onCountry={() => drill.open(null)} storyHref={null} /> : null}
            {...buildTopicMapProps({
              slug: topic.slug,
              subject: topic.subject,
              mapState,
              highlight: null,
              scopeCity: null,
              byState: states.data?.states,
              quotes: NO_QUOTES,
              cardSlot: null,
              href: (code) => storyHref(topic.slug, code, 'screen=overview'),
              reads,
              positions,
            })}
          />
        )}
      </div>
    </div>
  )
}

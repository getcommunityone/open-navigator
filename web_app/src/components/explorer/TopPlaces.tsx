import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchRankings, type RankingPlace } from '../../api/rankings'
import type { MeetingTopic } from '../../utils/meetingTopics'
import { STANCE_BAR_LEGEND } from '../../utils/decisionStanceBars'
import { evidenceHref } from '../../utils/rankings'
import ChartFrame from '../chart/ChartFrame'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'

export const TOP_PLACES = 5

const colorOf = (key: 'for' | 'against') => STANCE_BAR_LEGEND.find((l) => l.key === key)!.color

/** The ranked places on each side, strongest first. "Strongest" is the rankings page's own score, pulled toward the
 *  national rate where few spoke, so a place with a handful of speakers doesn't head the list. */
export function topPlaces(places: readonly RankingPlace[]) {
  const ranked = places.filter((p) => p.is_ranked)
  return {
    against: ranked
      .filter((p) => p.against_share > 0.5)
      .sort((a, b) => b.shrunk_against_share - a.shrunk_against_share)
      .slice(0, TOP_PLACES),
    for: ranked
      .filter((p) => p.against_share < 0.5)
      .sort((a, b) => a.shrunk_against_share - b.shrunk_against_share)
      .slice(0, TOP_PLACES),
  }
}

function PlaceRow({ place, side, topicId }: { place: RankingPlace; side: 'for' | 'against'; topicId: number }) {
  const sided = place.speakers_for + place.speakers_against
  const n = side === 'against' ? place.speakers_against : place.speakers_for
  const share = Math.round((n / sided) * 100)
  return (
    <li className="border-t border-slate-200 py-2">
      <Link to={evidenceHref(topicId, place)} className="text-sm font-semibold text-slate-900 hover:underline">
        {place.jurisdiction_name}, {place.state_code}
      </Link>
      <p className="text-xs text-slate-600">
        {share}% spoke {side} ({n.toLocaleString('en-US')} of {sided.toLocaleString('en-US')} speakers)
      </p>
      {/* All against on the left, all for on the right, the dot where this place's speakers fell. */}
      <div className="relative mt-1.5 h-2.5" aria-hidden>
        <div className="absolute inset-x-0 top-1 flex h-0.5">
          <span className="flex-1 opacity-50" style={{ background: colorOf('against') }} />
          <span className="flex-1 opacity-50" style={{ background: colorOf('for') }} />
        </div>
        <div className="absolute left-1/2 top-0 h-2.5 w-px bg-slate-400" />
        <div
          className="absolute top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full border border-slate-900 bg-white"
          style={{ left: `${(place.speakers_for / sided) * 100}%` }}
        />
      </div>
    </li>
  )
}

/** The sidebar's top places by the side their public speakers took (#5286), from the same rankings as "Where towns stand". */
export default function TopPlaces({ topic, stateCode, place }: { topic: MeetingTopic; stateCode: string | null; place: string }) {
  const q = useQuery({
    queryKey: ['rankings', topic.slug, '', stateCode ?? ''],
    queryFn: () => fetchRankings(topic.slug, undefined, stateCode ?? undefined),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  if (q.isError) return <LoadError what="the top places" />
  const data = q.data
  if (!data) {
    return (
      <p className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
        <InlineSkeleton width="20ch" />
      </p>
    )
  }
  const top = topPlaces(data.places)
  const ranked = data.places.filter((p) => p.is_ranked).length
  const where = stateCode ? place : 'the United States'
  const title = ranked
    ? `Top places in ${where} by what public speakers said`
    : `No place in ${where} has enough speakers on ${topic.label.toLowerCase()} to rank yet`
  return (
    <ChartFrame
      titleAs="h3"
      className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm"
      title={title}
      caption={`All questions on ${topic.label.toLowerCase()}, last ${data.window_months} months. Places with at least 10 speakers who took a side. Places with few speakers are scored closer to the national rate, so the order can differ from the percentages.`}
      legend={[
        { key: 'against', label: 'All against (left)', color: colorOf('against') },
        { key: 'for', label: 'All for (right)', color: colorOf('for') },
        { key: 'place', label: "Where the place's speakers fell", color: '#0f172a', shape: 'ring' },
      ]}
    >
      {ranked
        ? (['against', 'for'] as const).map((side) => (
            <section key={side} className="mt-2" aria-label={`Most speakers ${side}`}>
              <h4 className="text-xs font-semibold text-slate-500">Most speakers {side}</h4>
              {top[side].length ? (
                <ol className="m-0 list-none p-0">
                  {top[side].map((p) => (
                    <PlaceRow key={String(p.jurisdiction_id)} place={p} side={side} topicId={data.topic.topic_id} />
                  ))}
                </ol>
              ) : (
                <p className="text-xs text-slate-600">No ranked place had most speakers {side}.</p>
              )}
            </section>
          ))
        : null}
    </ChartFrame>
  )
}

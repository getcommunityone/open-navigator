// "What Tuscaloosa decided, by topic" on a town's front page (#5595): how many of its decisions belong to each topic, and the
// newest of the topic pressed. A count and the list it opens come from one table and one list of topics
// (api/decision_topics.py), so the two are always the same number.
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { fetchDecisionTopics, fetchDecisions, type DecisionListResponse, type PlaceDecisionTopics } from '../../api/decisions'
import type { PlaceIdentity } from '../../api/places'
import { OUTCOME_CHIP, outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import HowCalculated from '../stance/HowCalculated'
import { day } from './OfficialVotes'

const PARAM = 'topic'
const MAX_CHIPS = 6
/** Fewer decisions than this are simply listed: no one needs to sort four rows. */
const MIN_FOR_CHIPS = 5
const FIRST = 3
const MORE = 10

/** A result longer than this is a sentence, not a label: it stands under the title. */
const CHIP_CHARS = 48

const n = (count: number) => count.toLocaleString('en-US')
const count = (total: number, word: string) => `${n(total)} ${word}${total === 1 ? '' : 's'}`

/** The buttons: the largest topics, and the one the address names when it is a smaller one. */
// eslint-disable-next-line react-refresh/only-export-components
export function topicChips(data: PlaceDecisionTopics, asked: string | null) {
  if (data.total < MIN_FOR_CHIPS) return { chips: [], picked: null }
  const picked = data.topics.find((t) => t.slug === asked) ?? null
  const chips = data.topics.slice(0, MAX_CHIPS)
  return { chips: picked && !chips.includes(picked) ? [...chips, picked] : chips, picked }
}

/** Where the counts come from and what they leave out, behind the ⓘ. */
// eslint-disable-next-line react-refresh/only-export-components
export function topicsBasis(data: PlaceDecisionTopics, placeName: string): string {
  const none = data.total - data.topics.reduce((sum, t) => sum + t.decisions, 0)
  return [
    `These are the decisions we have read from ${count(data.meetings, 'recorded meeting')} of ${placeName}’s own government. Meetings we don’t hold or haven’t read yet are not counted.`,
    'AI names what each one is about from the meeting’s record and can make mistakes. We then sort them into a short list of topics.',
    none > 0 ? `${n(none)} of them ${none === 1 ? 'fits' : 'fit'} no topic and ${none === 1 ? 'is' : 'are'} only under All decisions.` : null,
    'Some were discussed or put off, not voted on. The words beside each one are the record’s own.',
  ].filter(Boolean).join(' ')
}

type Card = DecisionListResponse['items'][number]

function Row({ card }: { card: Card }) {
  const result = outcomeLabel(card.outcome)
  const title = plainDecisionTitle(card.headline, null)
  const short = result !== null && result.length <= CHIP_CHARS
  return (
    <li className="relative px-4 py-3.5 hover:bg-teal-50/60" data-testid="topic-decision">
      <p className="m-0 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-gray-600">
        {short && <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${OUTCOME_CHIP[outcomeTone(card.outcome)]}`}>{result}</span>}
        <span>{[card.meeting_type, card.date ? day(card.date) : null].filter(Boolean).join(' · ')}</span>
      </p>
      <h3 className="m-0 mt-1 text-base font-semibold leading-snug text-gray-900">
        {card.url ? <Link to={card.url} className="text-inherit no-underline after:absolute after:inset-0 hover:text-teal-800 hover:underline">{title}</Link> : title}
      </h3>
      {result && !short && <p className="m-0 mt-1 line-clamp-2 text-sm text-gray-700">{result}</p>}
      {/* Sent when a topic is pressed: what was decided, so a reader sees why it is under that topic. */}
      {card.description && <p className="m-0 mt-1 line-clamp-2 text-sm text-gray-700" data-testid="topic-decision-about">{card.description}</p>}
    </li>
  )
}

/** The drawing, apart from its requests, so it is tested without one. */
export function DecisionTopicsView({ placeName, data, asked, onPick, list, neutral = false }: {
  placeName: string
  data: PlaceDecisionTopics | undefined
  /** The topic the address names, or null. */
  asked: string | null
  onPick: (slug: string | null) => void
  list: { items: Card[]; total: number | null; failed: boolean; moreFailed?: boolean; busy: boolean; onRetry: () => void; onMore: (() => void) | null }
  /** Say that we take no position, on a page that doesn't say so above. */
  neutral?: boolean
}) {
  if (!data || data.total === 0) return null
  const { chips, picked } = topicChips(data, asked)
  const chip = (slug: string | null, label: string, size: number) => {
    const on = (picked?.slug ?? null) === slug
    return (
      <button
        key={slug ?? 'all'}
        type="button"
        aria-pressed={on}
        onClick={() => onPick(slug)}
        className={`min-h-[44px] rounded-full border px-4 text-[15px] font-semibold ${on ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-gray-300 bg-white text-gray-800 hover:bg-gray-50'}`}
      >
        {label} <span className={on ? 'font-normal text-white' : 'font-normal text-gray-600'}>{n(size)}</span>
      </button>
    )
  }
  return (
    <section className="mt-10 border-t-2 border-gray-900 pt-5" aria-labelledby="decision-topics" data-testid="decision-topics">
      <h2 id="decision-topics" className="m-0 text-xl font-bold text-gray-900">
        What {placeName} decided{chips.length > 0 && ', by topic'} <HowCalculated caption={{ basis: topicsBasis(data, placeName) }} />
      </h2>
      <p className="m-0 mt-0.5 text-sm text-gray-600" data-testid="decision-topics-count">
        {count(data.total, 'decision')} we have read, from {count(data.meetings, 'meeting')}
      </p>
      {chips.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Choose a topic">
          {chips.map((t) => chip(t.slug, t.label, t.decisions))}
          {chip(null, 'All decisions', data.total)}
        </div>
      )}
      <div className="mt-3" aria-busy={list.busy}>
        {list.failed ? (
          <LoadError what="these decisions" onRetry={list.onRetry} />
        ) : list.items.length === 0 ? (
          <PanelSkeleton what="these decisions" minHeight={230} />
        ) : (
          <>
            <p className="sr-only" role="status">
              {picked ? picked.label : 'All decisions'}: showing {list.items.length} of {n(list.total ?? list.items.length)}
            </p>
            <ul className={`m-0 list-none divide-y divide-gray-200 overflow-hidden rounded-xl border border-gray-200 bg-white p-0 ${list.busy ? 'opacity-60' : ''}`}>
              {list.items.map((c) => <Row key={c.url ?? c.headline} card={c} />)}
            </ul>
            {list.moreFailed && <p className="m-0 mt-2 text-sm text-gray-700" role="alert">The next decisions didn’t load.</p>}
            {list.onMore && (
              <button type="button" onClick={list.onMore} className="mt-1 inline-flex min-h-[44px] items-center font-semibold text-teal-800 hover:underline">
                {list.moreFailed ? 'Try again' : 'Show more'}
              </button>
            )}
          </>
        )}
      </div>
      {neutral && <p className="m-0 mt-2 text-sm text-gray-600">{NEUTRAL_LINE}</p>}
    </section>
  )
}

export default function DecisionTopics({ place, neutral }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>; neutral?: boolean }) {
  const id = place.jurisdiction_id
  const [params, setParams] = useSearchParams()
  const asked = params.get(PARAM)
  const topics = useQuery({ queryKey: ['town', 'decision-topics', id], queryFn: () => fetchDecisionTopics(id), staleTime: 10 * 60_000 })
  const picked = topics.data ? topicChips(topics.data, asked).picked : null
  const list = useInfiniteQuery({
    queryKey: ['town', 'decisions-on', id, picked?.slug ?? null],
    // `sort=recent`: the default order keeps only the disputed ones, so its total isn't the topic's.
    queryFn: ({ pageParam }) => fetchDecisions({ jurisdictionId: id, topic: picked?.slug, sort: 'recent', limit: pageParam === 0 ? FIRST : MORE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last) => {
      const seen = last.pagination.offset + last.items.length
      return last.items.length > 0 && seen < last.pagination.total ? seen : undefined
    },
    enabled: (topics.data?.total ?? 0) > 0,
    staleTime: 10 * 60_000,
    // Another topic of the same town keeps the rows in place while it loads; another town never shows this one's.
    placeholderData: (previous, query) => (query?.queryKey[2] === id ? previous : undefined),
  })
  const pick = (slug: string | null) =>
    setParams((prev) => {
      const next = new URLSearchParams(prev)
      if (slug) next.set(PARAM, slug)
      else next.delete(PARAM)
      return next
    }, { replace: true })
  const pages = list.data?.pages ?? []
  return (
    <DecisionTopicsView
      placeName={place.name}
      data={topics.data}
      asked={asked}
      onPick={pick}
      neutral={neutral}
      list={{
        items: pages.flatMap((p) => p.items),
        total: pages[0]?.pagination.total ?? null,
        // A later page that fails leaves the rows already read in place.
        failed: list.isError && pages.length === 0,
        moreFailed: list.isFetchNextPageError,
        busy: list.isPlaceholderData || list.isFetchingNextPage,
        onRetry: () => void list.refetch(),
        onMore: list.hasNextPage && !list.isPlaceholderData ? () => void list.fetchNextPage() : null,
      }}
    />
  )
}

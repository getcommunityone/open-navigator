// "How your officials voted" on a town's Government tab (#5632): the recorded votes on our topics, split votes first, each
// with every member's own vote. Everyone is shown the same way, in the record's order: no total, score or rank for anyone.
import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchOfficialVotes, type OfficialVoteItem, type OfficialVotesResponse } from '../../api/officialVotes'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { VOTE_COLORS } from '../home/compareLayers'
import HowCalculated from '../stance/HowCalculated'
import PanelSkeleton from '../loading/PanelSkeleton'

const FIRST = 4
const MORE = 20
const TOPICS_SHOWN = 6

/** Yes and No in the vote palette, never the for/against colours: a vote on one item isn't a side on the topic. */
const SIDES = [
  { vote: 'yes', label: 'Yes', color: VOTE_COLORS.mixed },
  { vote: 'no', label: 'No', color: VOTE_COLORS.split },
] as const
const OTHERS = [
  { vote: 'abstain', label: 'Abstained' },
  { vote: 'recused', label: 'Recused' },
  { vote: 'absent', label: 'Absent' },
] as const

export const HOW_VOTES_ARE_READ =
  'Each vote comes from the government’s own record: the votes it publishes, or its clerk’s record of the meeting. ' +
  'Where a clerk’s record says a vote was unanimous, the members it lists as present are shown as voting yes. ' +
  'Where a record gives only the result, no one is named. ' +
  'Topics are matched by the words of the item. ' +
  'We hold these records for some places and dates, so other votes may be missing.'

const day = (iso: string) => {
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

/** "Passed 4–2", "Failed 1–6", or the result alone when the record names no one. */
// eslint-disable-next-line react-refresh/only-export-components
export function resultWords(v: Pick<OfficialVoteItem, 'result' | 'yes' | 'no'>): string {
  const word = v.result === 'passed' ? 'Passed' : v.result === 'failed' ? 'Failed' : 'Voted'
  return v.yes != null && v.no != null ? `${word} ${v.yes}–${v.no}` : word
}

/** The recorded action, only when it says something the result doesn't: a Yes to "Tabled" isn't a Yes to the item. */
// eslint-disable-next-line react-refresh/only-export-components
export function actionWords(action: string | null | undefined): string | null {
  const a = (action ?? '').trim()
  if (!a || /^(approved?|adopt(ed)?|pass(ed)?|confirmed|motion|final passage|passed finally|enacted|authorized?|accepted?)\.?$/i.test(a)) return null
  const words = a === a.toUpperCase() ? a.toLowerCase() : a
  return words.charAt(0).toUpperCase() + words.slice(1)
}

function Members({ item }: { item: OfficialVoteItem }) {
  if (!item.names_known) return <p className="mt-3 text-sm text-gray-700">The record gives the result, not how each member voted.</p>
  const named = (vote: string) => (item.members ?? []).filter((m) => m.vote === vote).map((m) => m.name)
  return (
    <div className="mt-3 space-y-2">
      {SIDES.map(({ vote, label, color }) => {
        const names = named(vote)
        if (names.length === 0) return null
        return (
          <div key={vote} className="flex items-start gap-3" data-vote={vote}>
            <span className="mt-0.5 w-14 shrink-0 rounded px-2 py-1 text-center text-sm font-bold text-white" style={{ background: color }}>
              {label}
            </span>
            <ul className="flex min-w-0 flex-wrap gap-1.5" aria-label={`Voted ${label.toLowerCase()}`}>
              {names.map((n) => (
                <li key={n} className="rounded-full border bg-white px-2.5 py-1 text-sm font-medium text-gray-900" style={{ borderColor: color }}>
                  {n}
                </li>
              ))}
            </ul>
          </div>
        )
      })}
      {OTHERS.map(({ vote, label }) => {
        const names = named(vote)
        return names.length === 0 ? null : (
          <p key={vote} className="text-sm text-gray-600">
            {label}: {names.join(', ')}
          </p>
        )
      })}
    </div>
  )
}

function Vote({ item }: { item: OfficialVoteItem }) {
  const action = actionWords(item.action)
  return (
    <li className="px-4 py-4 sm:px-5" data-testid="official-vote">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-gray-600">
        <span
          className="rounded px-2 py-0.5 font-bold"
          style={item.is_split ? { background: '#FBEFE8', color: VOTE_COLORS.split } : { background: '#F0EFED', color: '#44403c' }}
        >
          {resultWords(item)}
        </span>
        <span>{day(item.meeting_date)}</span>
        {item.body_name && <span>{item.body_name}</span>}
      </div>
      <h3 className="mt-2 line-clamp-4 break-words text-base font-semibold leading-snug text-gray-900">
        {item.meeting_href ? (
          <Link to={item.meeting_href} className="hover:underline">
            {item.title}
          </Link>
        ) : (
          item.title
        )}
      </h3>
      {action && <p className="mt-1 text-sm text-gray-700">Action recorded: {action}</p>}
      <Members item={item} />
      <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {item.meeting_href && (
          <Link to={item.meeting_href} className="font-medium text-teal-800 underline hover:text-teal-900">
            Open the meeting
          </Link>
        )}
        {item.source_url && (
          <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="text-teal-800 underline hover:text-teal-900">
            {item.source_label}
          </a>
        )}
      </p>
    </li>
  )
}

export function OfficialVotesView({
  placeName,
  data,
  topic,
  allTopics,
  updating = false,
  onTopic,
  onAllTopics,
  onMore,
}: {
  placeName: string
  data: OfficialVotesResponse
  topic: string | null
  allTopics: boolean
  updating?: boolean
  onTopic: (slug: string | null) => void
  onAllTopics: () => void
  onMore: () => void
}) {
  const topics = data.topics ?? []
  const items = data.items ?? []
  const total = data.total ?? 0
  const split = data.split_total ?? 0
  const shown = allTopics ? topics : topics.filter((t, i) => i < TOPICS_SHOWN || t.query_id === topic)
  const chip = (on: boolean) =>
    `min-h-[40px] shrink-0 whitespace-nowrap rounded-full border px-3 text-sm font-medium ${on ? 'border-gray-900 bg-gray-900 text-white' : 'border-gray-300 bg-white text-gray-800 hover:border-gray-500'}`
  return (
    <section className="mt-8" aria-labelledby="official-votes" data-testid="official-votes">
      <h2 id="official-votes" className="text-2xl font-bold text-gray-900">
        How your officials voted <HowCalculated caption={{ basis: HOW_VOTES_ARE_READ }} />
      </h2>
      {topics.length === 0 ? (
        <p className="mt-2 text-gray-700">We don’t have a record of how each official in {placeName} voted yet.</p>
      ) : (
        <>
          <div className="-mx-1 mt-3 flex gap-2 overflow-x-auto px-1 pb-1 sm:flex-wrap sm:overflow-visible" role="group" aria-label="Pick a topic">
            <button type="button" className={chip(topic === null)} aria-pressed={topic === null} onClick={() => onTopic(null)}>
              All topics
            </button>
            {shown.map((t) => (
              <button key={t.query_id} type="button" className={chip(topic === t.query_id)} aria-pressed={topic === t.query_id} onClick={() => onTopic(t.query_id)}>
                {t.title} ({t.votes.toLocaleString()})
              </button>
            ))}
            {shown.length < topics.length && (
              <button type="button" className="min-h-[40px] shrink-0 whitespace-nowrap px-2 text-sm font-medium text-teal-800 underline" onClick={onAllTopics}>
                More topics
              </button>
            )}
          </div>
          <p className="mt-3 text-sm text-gray-700" aria-live="polite">
            {total.toLocaleString()} recorded {total === 1 ? 'vote' : 'votes'}
            {split > 0 ? `. Members split on ${split.toLocaleString()}, shown first.` : '. Members didn’t split on any.'}
          </p>
          <ul className={`mt-3 divide-y divide-gray-200 overflow-hidden rounded-xl border border-gray-200 bg-white ${updating ? 'opacity-60' : ''}`}>
            {items.map((v) => (
              <Vote key={v.id} item={v} />
            ))}
          </ul>
          {items.length < total && items.length < 100 && (
            <button type="button" onClick={onMore} className="mt-3 min-h-[44px] rounded-lg border border-gray-300 bg-white px-4 text-sm font-semibold text-gray-900 hover:border-gray-500">
              Show more votes
            </button>
          )}
        </>
      )}
      <p className="mt-3 text-xs text-gray-600">{NEUTRAL_LINE}</p>
    </section>
  )
}

export default function OfficialVotes({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const [topic, setTopic] = useState<string | null>(null)
  const [limit, setLimit] = useState(FIRST)
  const [allTopics, setAllTopics] = useState(false)
  const q = useQuery({
    queryKey: ['official-votes', jurisdictionId, topic, limit],
    queryFn: () => fetchOfficialVotes(jurisdictionId, topic, limit),
    placeholderData: keepPreviousData,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  if (q.isPending) return <div className="mt-8"><PanelSkeleton what="how officials voted" minHeight={320} /></div>
  if (q.isError) return <p className="mt-8 text-gray-700">We can’t show how officials voted right now. Please try again later.</p>
  return (
    <OfficialVotesView
      placeName={placeName}
      data={q.data}
      topic={topic}
      allTopics={allTopics}
      updating={q.isPlaceholderData}
      onTopic={(slug) => {
        setTopic(slug)
        setLimit(FIRST)
      }}
      onAllTopics={() => setAllTopics(true)}
      onMore={() => setLimit((n) => Math.min(100, n + MORE))}
    />
  )
}

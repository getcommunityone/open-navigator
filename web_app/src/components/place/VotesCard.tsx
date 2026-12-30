// "How your officials voted", short, on Home and a town's front page (#5633): the first two votes of the Government tab's list
// (#5632), split votes first, each with every member's own vote. Everyone is shown the same way, in the record's order: no
// total, score or rank for anyone. A place whose votes we don't hold has no card.
import { useQuery } from '@tanstack/react-query'
import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { OfficialVoteItem, OfficialVotesResponse } from '../../api/officialVotes'
import { townPath } from '../../utils/townPaths'
import { VOTE_COLORS } from '../home/compareLayers'
import HowCalculated from '../stance/HowCalculated'
import { actionWords, day, HOW_VOTES_ARE_READ, officialVotesQuery, OTHERS, resultWords, SIDES } from './OfficialVotes'

const SHOWN = 2

/** Who voted which way, a line for each: "Yes: Alder, Cedar". */
function Members({ item }: { item: OfficialVoteItem }) {
  if (!item.names_known) return <p className="m-0 mt-2 text-sm text-stone-700">The record gives the result, not how each member voted.</p>
  const named = (vote: string) => (item.members ?? []).filter((m) => m.vote === vote).map((m) => m.name)
  const others = OTHERS.flatMap(({ vote, label }) => (named(vote).length ? [`${label}: ${named(vote).join(', ')}`] : []))
  return (
    <div className="mt-2 space-y-1.5">
      {SIDES.map(({ vote, label, color }) =>
        named(vote).length === 0 ? null : (
          <p key={vote} className="m-0 flex items-start gap-2 text-[15px] leading-6 text-stone-900" data-vote={vote}>
            <span className="w-11 flex-none rounded text-center text-sm font-bold leading-6 text-white" style={{ background: color }}>{label}</span>
            <span className="min-w-0">{named(vote).join(', ')}</span>
          </p>
        ),
      )}
      {others.length > 0 && <p className="m-0 text-sm text-stone-600">{others.join('. ')}</p>}
    </div>
  )
}

function Vote({ item }: { item: OfficialVoteItem }) {
  const topic = item.topics?.[0]?.title
  const action = actionWords(item.action)
  return (
    <li className="py-3.5" data-testid="votes-card-vote">
      <p className="m-0 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-stone-600">
        <span className="rounded px-2 py-0.5 font-bold" style={item.is_split ? { background: '#FBEFE8', color: VOTE_COLORS.split } : { background: '#F0EFED', color: '#44403c' }}>
          {resultWords(item)}
        </span>
        <span>{day(item.meeting_date)}</span>
      </p>
      {topic && <p className="m-0 mt-1.5 text-sm font-bold text-teal-800">{topic}</p>}
      <h3 className="m-0 mt-0.5 line-clamp-3 break-words text-base font-bold leading-snug text-stone-900">
        {item.meeting_href ? <Link to={item.meeting_href} className="text-inherit no-underline hover:underline">{item.title}</Link> : item.title}
      </h3>
      {action && <p className="m-0 mt-1 text-sm text-stone-700">Action recorded: {action}</p>}
      <Members item={item} />
    </li>
  )
}

/** The drawing, apart from its request, so it is tested without one. `section`: part of a page's column, not a card beside it. */
export function VotesCardView({ placeId, placeName, data, section = false }: { placeId: string; placeName: string; data: OfficialVotesResponse | undefined; section?: boolean }) {
  const items = (data?.items ?? []).slice(0, SHOWN)
  if (!data || items.length === 0) return null
  const total = data.total ?? items.length
  return (
    <section className={section ? 'mt-8' : 'rounded-2xl border border-stone-200 bg-white p-4'} aria-labelledby="votes-card-h" data-testid="votes-card">
      <h2 id="votes-card-h" className={`m-0 font-display font-bold text-stone-900 ${section ? 'text-2xl' : 'text-lg'}`}>
        How your officials voted <HowCalculated caption={{ basis: HOW_VOTES_ARE_READ }} />
      </h2>
      <p className="m-0 text-sm text-stone-600" data-testid="votes-card-scope">{placeName}{(data.split_total ?? 0) > 0 && ' · split votes first'}</p>
      <ul className={`m-0 mt-1 list-none divide-y divide-stone-200 p-0 ${section ? 'mt-3 border-t-2 border-stone-900' : ''}`}>
        {items.map((v) => <Vote key={v.id} item={v} />)}
      </ul>
      {/* The number the Government tab says, from the same request. */}
      <Link to={`${townPath(placeId, 'government')}#official-votes`} className="inline-flex min-h-[44px] items-center gap-1 text-[15px] font-semibold text-teal-800 hover:underline">
        {total > items.length ? `All ${total.toLocaleString('en-US')} recorded votes` : 'See the record'}
        <ChevronRight size={16} aria-hidden="true" />
      </Link>
    </section>
  )
}

export default function VotesCard({ placeId, placeName, section }: { placeId: string; placeName: string; section?: boolean }) {
  const { data } = useQuery(officialVotesQuery(placeId))
  return <VotesCardView placeId={placeId} placeName={placeName} data={data} section={section} />
}

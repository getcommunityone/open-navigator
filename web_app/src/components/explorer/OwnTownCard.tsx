// The reader's own town beside the Local issues map (#5791): what it decided last, and the way to its page.
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { townMeetingsQuery } from '../../api/townMeetings'
import { useOwnTowns } from '../../hooks/useMyTowns'
import { justDecided } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import { formatRelativeDate } from '../../utils/relativeDate'
import { townPost } from '../feed/posts'
import InlineSkeleton from '../loading/InlineSkeleton'

const SHOWN = 3
/** A county's record id ends in its five-digit census number. Its page leads with its towns' stories, not with decisions. */
const COUNTY_ID = /_\d{5}$/

/**
 * Up to three of the town's newest decisions, picked the way its own page picks the ones it leads with, so the two agree.
 * Drawn only on the map of the town's own state, and only when there is a decision to show.
 */
export default function OwnTownCard({ state }: { state: string | null }) {
  const town = useOwnTowns().towns[0]
  const mine = town && state && town.label.endsWith(`, ${state}`) && !COUNTY_ID.test(town.id) ? town : null
  const meetings = useQuery({ ...townMeetingsQuery(mine?.id ?? ''), enabled: Boolean(mine), retry: 1 })
  if (!mine || meetings.isError) return null
  const posts = justDecided(meetings.data, SHOWN).map(townPost)
  if (!meetings.isPending && posts.length === 0) return null
  const name = mine.label.slice(0, -4)
  return (
    <section aria-labelledby="own-town" data-testid="own-town" className="rounded-xl border border-slate-200 bg-white p-4">
      <h2 id="own-town" className="m-0 !font-sans text-[15px] font-semibold leading-snug text-slate-900">
        Latest decisions in {name}
      </h2>
      {meetings.isPending ? (
        <p className="m-0 mt-2 min-h-[11rem] text-sm">
          <InlineSkeleton width="24ch" />
        </p>
      ) : (
        <ul className="m-0 mt-1 list-none divide-y divide-slate-200 p-0">
          {posts.map((p) => {
            const to = p.decisionUrl ?? p.meetingUrl
            const result = [p.outcome, p.vote].filter(Boolean).join(', ')
            return (
              <li key={p.key} className="py-2">
                {to ? (
                  <Link to={to} className="inline-flex min-h-[44px] items-center text-[14px] font-semibold leading-snug text-slate-900 hover:underline lg:min-h-0">
                    <span className="line-clamp-2">{p.headline}</span>
                  </Link>
                ) : (
                  <p className="m-0 line-clamp-2 text-[14px] font-semibold leading-snug text-slate-900">{p.headline}</p>
                )}
                <p className="m-0 mt-0.5 text-[13px] leading-snug text-slate-600">
                  {result ? <span className="font-semibold text-teal-900">{result}</span> : null}
                  {result && p.date ? ' · ' : null}
                  {p.date ? formatRelativeDate(p.date) : null}
                </p>
              </li>
            )
          })}
        </ul>
      )}
      <Link to={townPath(mine.id)} className="mt-1 inline-flex min-h-[44px] items-center font-semibold text-teal-800 hover:underline">
        Open {name}’s page →
      </Link>
    </section>
  )
}

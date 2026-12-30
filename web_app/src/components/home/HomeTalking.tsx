// "What people are talking about" on Home (#5566, from the prototypes of 2026-12-29): one count we hold, and a short list of
// our topics. It opens the page of that name (#5567), and the count is that page's own, from the same request, so the two
// can't differ.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, MessageSquareQuote } from 'lucide-react'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import { fmt } from '../../utils/stanceGame'
import type { LiveStory } from '../../utils/storyNav'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { COMMENT_YEAR, DATA_CENTERS, SAY_PATH, sayHref } from '../say/sayWords'
import { commentMetricsQuery } from './HomeQuotes'

/** The topics the card may list, in this order (#5566). One shows only while we have a page and real meetings for it. */
// eslint-disable-next-line react-refresh/only-export-components
export const TALKING_TOPICS = ['data-centers', 'license-plate-readers', 'short-term-rentals', 'guns', 'pickleball', 'water-fluoridation'] as const

/** Those of the short list that are live, under the name their own page has. */
// eslint-disable-next-line react-refresh/only-export-components
export const talkingTopics = (live: readonly LiveStory[]): LiveStory[] => TALKING_TOPICS.flatMap((id) => live.find((t) => t.id === id) ?? [])

/** "2,297 speakers on data centers, at 149 local governments in 2026"; words with no number when we don't hold one. */
// eslint-disable-next-line react-refresh/only-export-components
export function talkingLine(m: Pick<DataCenterCommentMetrics, 'comments' | 'governments'> | undefined, state?: string | null): string {
  if (!m || !(m.comments > 0) || !(m.governments > 0)) return 'Public speakers, in their own words'
  const speakers = m.comments === 1 ? '1 speaker' : `${fmt(m.comments)} speakers`
  const where = m.governments === 1 ? '1 local government' : `${fmt(m.governments)} local governments`
  return `${speakers} on data centers, at ${where} in ${state ? `${STATE_CODE_TO_NAME[state] ?? state}, ` : ''}${COMMENT_YEAR}`
}

const row = 'flex h-full min-h-[48px] items-center justify-between gap-2 px-4 py-2 leading-tight text-[15px] font-semibold text-stone-900 no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'

/** `topics`: the list under the banner, on the short Home. Without it the banner is one row in the feed. `waiting`: the topic
 *  list is still being read, so its room is held instead of showing part of it. `state`: the page is about one state or all of
 *  them (/meetings, #5596), so the count and the page it opens are that state's. `inFeed`: a row between two decisions (#5633),
 *  where a state with no speaker on record gives way to the whole country. */
export default function HomeTalking({ topics, waiting = false, state: asked = null, inFeed = false }: { topics?: readonly LiveStory[]; waiting?: boolean; state?: string | null; inFeed?: boolean }) {
  const own = useQuery(commentMetricsQuery(asked))
  const none = inFeed && asked !== null && (own.isError || (own.isSuccess && !(own.data.comments > 0)))
  const country = useQuery({ ...commentMetricsQuery(null), enabled: none })
  const [q, state] = none ? [country, null] : [own, asked]
  const Title = inFeed ? 'h3' : 'h2'
  const inside = (
    <>
      <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#0f766e] text-white" aria-hidden="true"><MessageSquareQuote size={20} /></span>
      <span className="min-w-0 flex-1">
        <Title className="m-0 font-display text-lg font-bold leading-tight text-[#115e59] min-[900px]:text-xl">What people are talking about</Title>
        {/* Its room is held while the count loads, so nothing under it moves. */}
        <span className="block min-h-[40px] text-sm text-stone-700 min-[480px]:min-h-[20px]" data-testid="talking-line">{q.isPending ? '' : talkingLine(q.data, state)}</span>
      </span>
      <ChevronRight size={20} className="flex-none text-[#0f766e]" aria-hidden="true" />
    </>
  )
  const banner = 'flex min-h-[72px] items-center gap-3 border-l-4 border-l-[#0f766e] px-4 py-3 text-inherit no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'
  return (
    <section className="overflow-hidden rounded-2xl border border-stone-200 bg-white" data-testid="home-talking">
      <Link to={state ? sayHref(DATA_CENTERS, state) : SAY_PATH} className={banner}>{inside}</Link>
      {topics && waiting && <div className="min-h-[105px] border-t border-stone-200 min-[640px]:min-h-[49px]" aria-hidden="true" data-testid="home-talking-waiting" />}
      {topics && !waiting && topics.length > 0 && (
        // Each cell draws its own line, so a last row that isn't full has no grey block.
        <ul className="grid list-none grid-cols-2 gap-px border-t border-stone-200 p-0 min-[640px]:grid-cols-3" aria-label="Topics" data-testid="home-talking-topics">
          {topics.map((t) => (
            <li key={t.id} className="shadow-[0_0_0_1px_#e7e5e4] last:odd:col-span-2 min-[640px]:last:odd:col-span-1">
              <Link to={`/stories/${encodeURIComponent(t.id)}`} className={row}>
                {t.title}
                <ChevronRight size={16} className="flex-none text-[#0f766e]" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

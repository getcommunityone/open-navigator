// "What people are talking about" on Home (#5566, from the prototypes of 2026-12-28): one count we hold, and a short list of
// our topics. The count is the one the data center topic page prints, from the same request, so the two can't differ.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, MessageSquareQuote } from 'lucide-react'
import { fetchDataCenterCommentMetrics, type DataCenterCommentMetrics } from '../../api/dataCenters'
import routes from '../../data/seo/routes.json'
import { fmt } from '../../utils/stanceGame'
import type { LiveStory } from '../../utils/storyNav'

const PAGE = '/what-people-say'

/** The page behind the banner once the site has it (#5567); until then, the quotes further down Home. */
// eslint-disable-next-line react-refresh/only-export-components
export const TALKING_HREF = (routes.routes as { path: string }[]).some((r) => r.path === PAGE) ? PAGE : '#quotes'

const YEAR = 2026

/** The topic page's key (`CommentMetricsBlock`), so opening that page asks nothing new. */
// eslint-disable-next-line react-refresh/only-export-components
export const talkingQuery = {
  queryKey: ['dc-comment-metrics', YEAR, 'national', ''] as const,
  queryFn: () => fetchDataCenterCommentMetrics({ year: YEAR }),
  staleTime: 5 * 60_000,
  retry: 1,
}

/** "2,297 speakers on data centers, at 149 local governments in 2026"; words with no number when we don't hold one. */
// eslint-disable-next-line react-refresh/only-export-components
export function talkingLine(m: Pick<DataCenterCommentMetrics, 'comments' | 'governments'> | undefined): string {
  if (!m || !(m.comments > 0) || !(m.governments > 0)) return 'Public speakers, in their own words'
  const speakers = m.comments === 1 ? '1 speaker' : `${fmt(m.comments)} speakers`
  const where = m.governments === 1 ? '1 local government' : `${fmt(m.governments)} local governments`
  return `${speakers} on data centers, at ${where} in ${YEAR}`
}

const row = 'flex min-h-[48px] items-center justify-between gap-2 px-4 text-[15px] font-semibold text-stone-900 no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'

/** `topics`: the list under the banner. Without it the banner is one row in the feed. */
export default function HomeTalking({ topics }: { topics?: readonly LiveStory[] }) {
  const q = useQuery(talkingQuery)
  const Title = topics ? 'h2' : 'h3'
  const inside = (
    <>
      <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#0f766e] text-white" aria-hidden="true"><MessageSquareQuote size={20} /></span>
      <span className="min-w-0 flex-1">
        <Title className="m-0 font-display text-lg font-bold leading-tight text-[#115e59] min-[900px]:text-xl">What people are talking about</Title>
        {/* Its room is held while the count loads, so nothing under it moves. */}
        <span className="block min-h-[20px] text-sm text-stone-700" data-testid="talking-line">{q.isPending ? '' : talkingLine(q.data)}</span>
      </span>
      <ChevronRight size={20} className="flex-none text-[#0f766e]" aria-hidden="true" />
    </>
  )
  const banner = 'flex min-h-[72px] items-center gap-3 border-l-4 border-l-[#0f766e] px-4 py-3 text-inherit no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'
  return (
    <section className="overflow-hidden rounded-2xl border border-stone-200 bg-white" data-testid="home-talking">
      {TALKING_HREF.startsWith('#') ? <a href={TALKING_HREF} className={banner}>{inside}</a> : <Link to={TALKING_HREF} className={banner}>{inside}</Link>}
      {topics && topics.length > 0 && (
        // Each cell draws its own line, so a last row that isn't full has no grey block.
        <ul className="grid list-none grid-cols-2 gap-px border-t border-stone-200 p-0 min-[900px]:grid-cols-4" aria-label="Topics" data-testid="home-talking-topics">
          {topics.map((t) => (
            <li key={t.id} className="shadow-[0_0_0_1px_#e7e5e4] last:odd:col-span-2 min-[900px]:last:odd:col-span-1">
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

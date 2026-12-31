// Home's "What people say at meetings" (#5492, #5532): things public speakers said at public meetings, in their own words.
// The API picks them: for each topic, one speaker for and one against on the same question. One card is one topic with both
// of its speakers, so neither side is ever on screen, or cut off, alone. A row says which side in the question's own
// words, never names the speaker, and opens our own meeting page at that second. The heading opens the full page,
// /what-people-say (#5567), with its count.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, Play } from 'lucide-react'
import { fetchDataCenterCommentMetrics } from '../../api/dataCenters'
import { fetchHomeQuotes, type HomeQuote } from '../../api/meetingQuotes'
import { meetingPageHref } from '../../lib/meetingHref'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { bannerLine, COMMENT_YEAR, DATA_CENTERS, sayHref } from '../say/sayWords'
import { playLabel, quoteDate } from '../stance/quoteCardUtils'

/** Who speaks, and where: the state the answer is held to, or the whole country (scope label rule). */
// eslint-disable-next-line react-refresh/only-export-components
export const quotesScope = (state: string | null | undefined) => `Public speakers, in their own words · ${state ? (STATE_CODE_TO_NAME[state] ?? state) : 'National'}`

/** How the quotes are picked, in plain words, where the reader sees it. */
export const QUOTES_NOTE = 'For each topic, one speaker for and one against, sorted by AI. Speakers aren’t named, and a picture is from the meeting, not of the speaker. Captions can mishear, so check the recording.'

/** "Cullman, AL", or the place alone when the record has no state. */
// eslint-disable-next-line react-refresh/only-export-components
export function quotePlace(q: Pick<HomeQuote, 'jurisdiction_name' | 'state_code'>): string {
  return q.state_code ? `${q.jurisdiction_name}, ${q.state_code}` : q.jurisdiction_name
}

/** The quotes by question, in the API's order. A question with one side only is left out: the row never shows one side. */
// eslint-disable-next-line react-refresh/only-export-components
export function quotePairs(quotes: readonly HomeQuote[]): HomeQuote[][] {
  const by = new Map<string, HomeQuote[]>()
  for (const q of quotes) by.set(q.proposition_slug, [...(by.get(q.proposition_slug) ?? []), q])
  return [...by.values()].filter((qs) => new Set(qs.map((q) => q.side)).size === 2)
}

const still = (videoId: string) => `https://i.ytimg.com/vi/${encodeURIComponent(videoId)}/mqdefault.jpg`

type ShownQuote = Pick<HomeQuote, 'jurisdiction_name' | 'state_code' | 'meeting_date' | 'video_id' | 'start_seconds' | 'side_label' | 'quote'>

/** One quote, pressable as a whole. `showPlay` writes "Hear it at 7:42" out, where there is room for it. */
export function QuoteLink({ q, testId = 'home-quote', showPlay = false }: { q: ShownQuote; testId?: string; showPlay?: boolean }) {
  const where = [quotePlace(q), quoteDate(q.meeting_date)].filter(Boolean).join(' · ')
  const href = meetingPageHref({ videoId: q.video_id, startSeconds: q.start_seconds })
  const body = (
    <>
      {href && (
        // The meeting's own picture. The dark ground shows while it loads, or when YouTube has none.
        <span className="relative block h-[60px] w-[80px] flex-none overflow-hidden rounded-lg bg-[#134e4a]" aria-hidden="true">
          <img src={still(q.video_id)} alt="" width={80} height={60} loading="lazy" decoding="async" className="h-full w-full object-cover" />
          <span className="absolute inset-0 grid place-items-center">
            <span className="grid h-7 w-7 place-items-center rounded-full border border-white bg-black/60 text-white"><Play size={13} fill="currentColor" /></span>
          </span>
        </span>
      )}
      <span className="block min-w-0 flex-1">
        {/* The same plain chip for both sides: which side it is, in the question's own words. */}
        <span className="inline-block rounded-full border border-stone-300 bg-white px-2 py-0.5 text-xs font-semibold text-stone-800" data-testid={`${testId}-side`}>{q.side_label}</span>
        <q className="mt-1 block font-display text-base font-semibold leading-snug text-stone-900 before:content-['“'] after:content-['”']">{q.quote}</q>
        <span className="mt-1 block text-xs font-semibold text-stone-600">{where}</span>
        {href && (showPlay ? <span className="mt-1 block text-sm font-semibold text-teal-800">{playLabel(q.start_seconds)}</span> : <span className="sr-only">. {playLabel(q.start_seconds)}</span>)}
      </span>
    </>
  )
  const box = 'flex items-start gap-3 rounded-xl p-2'
  return href ? (
    <Link
      to={href}
      data-testid={`${testId}-hear`}
      className={`${box} text-inherit no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-700`}
    >
      {body}
    </Link>
  ) : (
    <div className={box}>{body}</div>
  )
}

const BOX = 'mx-auto max-w-[1240px] px-4 pt-3 min-[900px]:px-6 min-[900px]:pt-4'
/** Three across on a computer, two on a tablet, one on a phone, and every topic on each of them (#5566). */
const GRID = 'mt-2 grid list-none gap-3 p-0 [grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr))] min-[900px]:mt-3 min-[900px]:gap-4'
/** How many topics are drawn at the most. */
const TOPICS = 3

/**
 * The drawing. Pure, so it is tested without a request. While the quotes load it holds its room so the page under it doesn't
 * jump; once loaded with no pair (or a failed load) nothing is drawn.
 */
export function HomeQuotesView({ quotes, pending = false, counts = null, state = null }: { quotes: HomeQuote[]; pending?: boolean; /** The banner's count line; left out until we have it. */ counts?: string | null; /** The state the quotes are held to. */ state?: string | null }) {
  if (pending) {
    return (
      <div className={BOX} aria-hidden="true" data-testid="home-quotes-wait">
        <div className="h-[92px] rounded-2xl border border-[#99f6e4] bg-[#f0fdfa]" />
        <div className={GRID}>
          {Array.from({ length: TOPICS }, (_, i) => (
            <div key={i} className="h-[250px] rounded-2xl border border-stone-200 bg-white" />
          ))}
        </div>
      </div>
    )
  }
  const pairs = quotePairs(quotes).slice(0, TOPICS)
  if (pairs.length === 0) return null
  return (
    <section id="quotes" className={`${BOX} scroll-mt-[var(--site-header-h,104px)]`} aria-labelledby="home-quotes-h" data-testid="home-quotes">
      <Link
        to={sayHref(DATA_CENTERS, state)}
        data-testid="home-quotes-banner"
        className="flex items-center gap-3 rounded-2xl border border-[#99f6e4] bg-[#f0fdfa] px-4 py-2.5 no-underline hover:border-teal-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 min-[900px]:px-6 min-[900px]:py-3"
      >
        <span className="h-6 font-display text-5xl font-black leading-none text-[#115e59]" aria-hidden="true">“</span>
        <div className="min-w-0 flex-1">
          <h2 id="home-quotes-h" className="font-display text-xl font-bold leading-tight text-[#115e59] min-[900px]:text-2xl">What people say at meetings</h2>
          <p className="m-0 text-sm font-semibold text-[#115e59]">{quotesScope(state)}</p>
          {counts && <p className="m-0 text-sm text-[#115e59]" data-testid="home-quotes-count">{counts}</p>}
        </div>
        <ChevronRight className="flex-none text-[#115e59]" size={24} aria-hidden="true" />
      </Link>
      <ul className={GRID} aria-label="Topics">
        {pairs.map((qs) => (
          <li key={qs[0]!.proposition_slug} className="rounded-2xl border border-stone-200 bg-white p-2 pt-3" data-testid="home-quote-topic">
            <h3 className="px-2 text-sm font-bold text-teal-800">{qs[0]!.topic_name}</h3>
            <ul className="mt-1 list-none space-y-1 p-0">
              {qs.map((q) => <li key={q.meeting_reading_side_id} data-testid="home-quote"><QuoteLink q={q} /></li>)}
            </ul>
          </li>
        ))}
      </ul>
      <p className="m-0 mt-2 text-xs text-stone-600">{QUOTES_NOTE}</p>
    </section>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export const quotesQuery = (state: string | null) => ({
  queryKey: ['meeting-quotes', 'home', state ?? 'national'] as const,
  queryFn: () => fetchHomeQuotes(state),
  staleTime: 10 * 60_000,
  retry: 1,
})

/** The data center counts for a place, under the topic page's own key, so the two never show different numbers. `townId`: a town
 *  and its own governments (#5831), and then the state isn't asked for. */
// eslint-disable-next-line react-refresh/only-export-components
export const commentMetricsQuery = (state: string | null, townId: string | null = null) => ({
  queryKey: ['dc-comment-metrics', COMMENT_YEAR, townId ? 'town' : (state ?? 'national'), townId ?? ''] as const,
  queryFn: () => fetchDataCenterCommentMetrics({ year: COMMENT_YEAR, ...(townId ? { townId } : { state: state ?? undefined }) }),
  staleTime: 5 * 60_000,
  retry: 1,
})

/** `state`: the reader's own (#5633). A state with no topic that has both sides on record gets the whole country's. */
export default function HomeQuotes({ state = null }: { state?: string | null }) {
  const { data, isPending } = useQuery(quotesQuery(state))
  const items = data?.items ?? []
  // The count is of the same place as the quotes under it, whichever that turned out to be.
  const held = data?.state_code ?? null
  const metrics = useQuery({ ...commentMetricsQuery(held), enabled: items.length > 0 })
  return <HomeQuotesView quotes={items} pending={isPending} counts={bannerLine(metrics.data)} state={held} />
}

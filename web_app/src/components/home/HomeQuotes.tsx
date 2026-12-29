// Home's "What people say at meetings" row (#5492): a few things public speakers said at public meetings, in their own
// words. The API picks them: for each topic, one speaker for and one against on the same question, so the row never shows
// one side alone. A card says which side in the question's own words, never names the speaker, and its link opens our own
// meeting page at that second.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchHomeQuotes, type HomeQuote } from '../../api/meetingQuotes'
import { meetingPageHref } from '../../lib/meetingHref'
import { playLabel, quoteDate } from '../stance/quoteCardUtils'
import { WatchReelsLink } from '../reels/ReelsStrip'

/** The row isn't filtered by the reader's town, and says so (scope label rule). */
export const QUOTES_SCOPE = 'From meetings we’ve read · National'

/** How the quotes are picked, in plain words, where the reader sees it. */
export const QUOTES_NOTE = 'For each topic, one speaker for and one against, sorted by AI. Speakers aren’t named. Captions can mishear, so check the recording.'

/** Who spoke. The row quotes public speakers only, and never by name. */
export const SPEAKER_WORDS = 'A public speaker'

/** "Cullman, AL", or the place alone when the record has no state. */
// eslint-disable-next-line react-refresh/only-export-components
export function quotePlace(q: Pick<HomeQuote, 'jurisdiction_name' | 'state_code'>): string {
  return q.state_code ? `${q.jurisdiction_name}, ${q.state_code}` : q.jurisdiction_name
}

function QuoteCard({ q }: { q: HomeQuote }) {
  const where = [quotePlace(q), quoteDate(q.meeting_date)].filter(Boolean).join(' · ')
  const href = meetingPageHref({ videoId: q.video_id, startSeconds: q.start_seconds })
  const hear = playLabel(q.start_seconds)
  return (
    <li className="flex w-[280px] shrink-0 snap-start" data-testid="home-quote">
      <figure className="m-0 flex w-full flex-col rounded-2xl border border-stone-200 bg-stone-50 p-4">
        <p className="m-0 text-xs font-bold text-teal-800">{q.topic_name}</p>
        {/* The same plain chip for both sides: which side it is, in the question's own words. */}
        <p className="m-0 mt-1" data-testid="home-quote-side">
          <span className="inline-block rounded-full border border-stone-300 bg-white px-2 py-0.5 text-xs font-semibold text-stone-800">{q.side_label}</span>
        </p>
        <blockquote className="m-0 mt-2 font-display text-[17px] font-semibold leading-snug text-stone-900">“{q.quote}”</blockquote>
        <figcaption className="mt-auto pt-3">
          <span className="block text-sm font-bold text-stone-900">{SPEAKER_WORDS}</span>
          <span className="block text-xs text-stone-600">{where}</span>
          {href && (
            <Link
              to={href}
              data-testid="home-quote-hear"
              aria-label={`${hear}: ${SPEAKER_WORDS}, ${q.side_label}, ${where}`}
              className="mt-1 inline-flex min-h-[44px] items-center gap-1.5 text-sm font-bold text-teal-800 underline underline-offset-4 hover:text-teal-950 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
            >
              <span aria-hidden="true">▶</span>
              {hear}
            </Link>
          )}
        </figcaption>
      </figure>
    </li>
  )
}

const BOX = 'mx-auto max-w-[1240px] px-4 pt-4 min-[900px]:px-6'

/**
 * The row's drawing. Pure, so it is tested without a request. While the quotes load, the row holds its room so the page
 * under it doesn't jump; once loaded with no quote (or a failed load) nothing is drawn. `reels` is the link to Reels
 * beside the heading (#5498): below 480 px it is on a line of its own under the heading.
 */
export function HomeQuotesView({ quotes, pending = false, reels = null }: { quotes: HomeQuote[]; pending?: boolean; reels?: ReactNode }) {
  if (pending) {
    return (
      <div className={BOX} aria-hidden="true" data-testid="home-quotes-wait">
        {/* Taller below 480 px, where the link to Reels has a line of its own under the heading. */}
        <div className="h-[468px] rounded-2xl border border-stone-200 bg-white min-[480px]:h-[416px] min-[900px]:h-[400px]" />
      </div>
    )
  }
  if (quotes.length === 0) return null
  return (
    <section className={BOX} aria-labelledby="home-quotes-h" data-testid="home-quotes">
      <div className="rounded-2xl border border-stone-200 bg-white p-4">
        <div className="flex flex-wrap items-end justify-between gap-x-4">
          <div className="min-w-0">
            <p className="m-0 text-xs font-semibold text-stone-600">{QUOTES_SCOPE}</p>
            <h2 id="home-quotes-h" className="font-display text-xl font-bold text-stone-900">What people say at meetings</h2>
          </div>
          {/* Below 480 px the link has a line of its own whatever its label says, so a count that arrives after the
              quotes can't move the cards. Pulled in a little, so the 44 px target doesn't take its full height. */}
          {reels && <div className="-my-1 ml-auto flex justify-end max-[479px]:basis-full">{reels}</div>}
        </div>
        {/* The padding keeps a link's focus ring inside the scrolling box, which would cut it off. */}
        <ul className="-mx-1 mt-1 flex list-none snap-x snap-proximity scroll-px-1 gap-3 overflow-x-auto overscroll-x-contain p-1 pb-2 [scrollbar-width:thin]" aria-label="Quotes from public meetings">
          {quotes.map((q) => <QuoteCard key={q.meeting_reading_side_id} q={q} />)}
        </ul>
        <p className="m-0 mt-1 text-xs text-stone-600">{QUOTES_NOTE}</p>
      </div>
    </section>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export const quotesQuery = {
  queryKey: ['meeting-quotes', 'home'] as const,
  queryFn: fetchHomeQuotes,
  staleTime: 10 * 60_000,
  retry: 1,
}

export default function HomeQuotes() {
  const { data, isPending } = useQuery(quotesQuery)
  return <HomeQuotesView quotes={data?.items ?? []} pending={isPending} reels={<WatchReelsLink />} />
}

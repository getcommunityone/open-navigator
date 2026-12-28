// One meeting in the feed: who, where and when, what was decided, the recording, and what to do next. The outcome with
// its vote and Save sit in one row above the picture (#5475).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { highlightSnippet } from '../../lib/highlight'
import { formatTimestamp } from '../../lib/timestamp'
import { formatRelativeDate } from '../../utils/relativeDate'
import { AiSummaryLabel } from '../HeadlineSummary'
import MeetingThumbnail from '../MeetingThumbnail'
import SaveDecisionButton from '../SaveDecisionButton'
import type { FeedPost } from './posts'

const YT_ID = /^[A-Za-z0-9_-]{11}$/
const action = 'inline-flex min-h-[44px] items-center rounded-lg px-3 text-sm font-semibold text-teal-800 hover:bg-teal-50'
const external = (url: string) => /^https?:\/\//.test(url)

function To({ url, className, label, children }: { url: string; className?: string; label?: string; children: React.ReactNode }) {
  return external(url) ? (
    <a href={url} target="_blank" rel="noopener noreferrer" className={className} aria-label={label}>{children}</a>
  ) : (
    <Link to={url} state={{ fromHome: true }} className={className} aria-label={label}>{children}</Link>
  )
}

function Share({ url, title }: { url: string; title: string }) {
  const [copied, setCopied] = useState(false)
  const share = async () => {
    const full = new URL(url, window.location.origin).toString()
    try {
      if (navigator.share) await navigator.share({ title, url: full })
      else {
        await navigator.clipboard.writeText(full)
        setCopied(true)
      }
    } catch {
      // The reader closed the share sheet, or the browser refused: nothing was shared, so nothing is claimed.
    }
  }
  return (
    <button type="button" className={action} onClick={() => void share()}>
      {copied ? 'Link copied' : 'Share'}
    </button>
  )
}

export default function FeedPostCard({ post: p }: { post: FeedPost }) {
  const when = p.date ? formatRelativeDate(p.date) : ''
  const at = p.startSeconds ? formatTimestamp(p.startSeconds) : null
  const video = p.videoId && YT_ID.test(p.videoId) ? p.videoId : null
  return (
    <article className="overflow-hidden rounded-2xl border border-stone-200 bg-white">
      <div className="p-4">
        <div className="flex items-start gap-3">
          <span aria-hidden="true" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-teal-700 font-bold text-white">
            {p.place.charAt(0).toUpperCase() || '·'}
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-stone-900">{[p.place, p.body].filter(Boolean).join(' · ')}</p>
            <p className="text-sm text-stone-600">{when}</p>
          </div>
        </div>
        <h3 className="font-display mt-3 text-xl font-bold leading-snug text-stone-900">
          {p.meetingUrl || p.decisionUrl ? <To url={(p.meetingUrl ?? p.decisionUrl)!} className="hover:underline">{p.headline}</To> : p.headline}
        </h3>
        {p.summary && (
          <div className="mt-2">
            <AiSummaryLabel />
            <p className="mt-1 line-clamp-3 text-[15px] leading-snug text-stone-700">{p.summary}</p>
          </div>
        )}
        {p.excerpt && (
          <div className="mt-2">
            {p.excerptLabel && <p className="text-xs font-semibold text-stone-600">Mentions · {p.excerptLabel}</p>}
            <p className="line-clamp-3 text-[15px] leading-snug text-stone-700">{highlightSnippet(p.excerpt)}</p>
          </div>
        )}
        {p.note && <p className="mt-2 text-sm text-stone-600">{p.note}</p>}
        {(p.outcome || p.decisionId) && (
          <div className="mt-3 flex items-center gap-2" data-testid="card-row">
            {p.outcome && (
              <span className="line-clamp-1 min-w-0 rounded-full border border-stone-300 px-2.5 py-1 text-xs font-semibold text-stone-800" data-testid="card-outcome">
                {p.outcome}
              </span>
            )}
            {p.decisionId && (
              <span className="ml-auto flex shrink-0">
                <SaveDecisionButton entry={{ id: p.decisionId, headline: p.headline, place: p.place, date: p.date ?? null }} />
              </span>
            )}
          </div>
        )}
      </div>
      {video && p.meetingUrl && (
        <To url={p.meetingUrl} className="relative block" label={`Watch: ${p.headline}`}>
          <MeetingThumbnail videoId={video} alt={p.headline} place={p.place} date={p.date ?? undefined} />
          {at && <span className="absolute bottom-2 right-2 rounded bg-black/80 px-2 py-0.5 text-xs font-semibold text-white">{at}</span>}
        </To>
      )}
      <div className="flex flex-wrap items-center gap-1 border-t border-stone-200 px-2 py-1">
        {p.meetingUrl && <To url={p.meetingUrl} className={action}>{at ? `Watch at ${at}` : video ? 'Watch meeting' : 'Open meeting'}</To>}
        {p.decisionUrl && <To url={p.decisionUrl} className={action}>Decision record</To>}
        {(p.meetingUrl ?? p.decisionUrl) && <Share url={(p.meetingUrl ?? p.decisionUrl)!} title={p.headline} />}
      </div>
    </article>
  )
}

// One meeting in the feed (#5532, from the prototypes of 2026-12-28): the recording's picture with the headline, the place
// and date, and the outcome with its vote over it; under it what to do next. A meeting with no picture is the same card on
// plain teal, and shorter. Why the card is here (a followed topic's passage) is always in sight; the AI summary opens.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, FileText, Play, Share2 } from 'lucide-react'
import { highlightSnippet } from '../../lib/highlight'
import { formatTimestamp } from '../../lib/timestamp'
import { formatRelativeDate } from '../../utils/relativeDate'
import FollowTargetButton from '../FollowTargetButton'
import { AiSummaryLabel } from '../HeadlineSummary'
import MeetingThumbnail from '../MeetingThumbnail'
import SaveDecisionButton from '../SaveDecisionButton'
import type { FeedPost } from './posts'

const YT_ID = /^[A-Za-z0-9_-]{11}$/
const action = 'inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-2 min-[420px]:px-3 text-sm font-semibold text-stone-900 hover:bg-stone-100'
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
    <button type="button" className={action} aria-label={copied ? undefined : `Share: ${title}`} onClick={() => void share()}>
      <Share2 size={16} aria-hidden="true" />
      {copied ? 'Link copied' : 'Share'}
    </button>
  )
}

const NONE: ReadonlySet<string> = new Set()

/**
 * What the white button on the picture says. It opens our meeting page, at the moment the card is about when we know it. A
 * meeting we hold no page for opens on the government's own site, and the button says so (#4912).
 */
// eslint-disable-next-line react-refresh/only-export-components
export function watchLabel(p: Pick<FeedPost, 'startSeconds' | 'meetingUrl'>, hasVideo: boolean): string {
  if (p.meetingUrl && external(p.meetingUrl)) return 'View the source'
  if (!hasVideo) return 'Open meeting'
  return p.startSeconds ? `Watch at ${formatTimestamp(p.startSeconds)}` : 'Watch meeting'
}

export default function FeedPostCard({ post: p, followed = NONE }: {
  post: FeedPost
  /** The ids of the places the reader follows, from the page's own list, so a card asks the server nothing. */
  followed?: ReadonlySet<string>
}) {
  const [open, setOpen] = useState(false)
  const video = p.videoId && YT_ID.test(p.videoId) ? p.videoId : null
  // Our own page for the record; a headline never links to the source site (#4912).
  const url = [p.meetingUrl, p.decisionUrl].find((u) => u && !external(u)) ?? null
  const where = [p.place, p.body, p.date ? formatRelativeDate(p.date) : ''].filter(Boolean).join(' · ')
  return (
    <article className="overflow-hidden rounded-2xl border border-stone-200 bg-white">
      {/* The box keeps the picture's shape and grows when a long headline needs more. The words sit on their own dark ground,
          so they can be read over any picture. That ground is raised with a z-index and is not `relative`: the headline's hit
          area must be measured from the whole box, so a press anywhere on the picture opens the meeting. */}
      <div className={`relative flex flex-col justify-end overflow-clip bg-[#134e4a] text-white ${video ? 'aspect-[6/5] min-[480px]:aspect-[16/10] min-[640px]:aspect-[2/1]' : ''}`} data-testid="card-picture">
        {video && <MeetingThumbnail fill videoId={video} alt="" />}
        <div className={`z-[1] px-4 pb-4 ${video ? 'bg-[linear-gradient(to_top,rgba(0,0,0,0.9),rgba(0,0,0,0.7)_calc(100%-56px),transparent)] pt-[60px]' : 'pt-4'}`} data-testid="card-words">
          <h3 className="font-display text-xl font-bold leading-snug text-white [text-wrap:balance] min-[640px]:text-2xl">
            {url ? (
              // The whole picture opens the meeting: the link's hit area covers it, under the button.
              <To url={url} className="text-white no-underline after:absolute after:inset-0 after:content-[''] hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">{p.headline}</To>
            ) : (
              p.headline
            )}
          </h3>
          {where && <p className="m-0 mt-1 text-sm font-semibold text-stone-100">{where}</p>}
          <div className="mt-2 flex min-h-[44px] flex-wrap items-center gap-2">
            {p.outcome && <span className="mr-auto text-[15px] font-bold text-[#99f6e4]" data-testid="card-outcome">{p.outcome}</span>}
            {p.meetingUrl && (
              <To
                url={p.meetingUrl}
                label={`${watchLabel(p, Boolean(video))}: ${p.headline}`}
                className="relative ml-auto inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-white px-4 text-sm font-bold text-[#115e59] no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                {video && <Play size={14} fill="currentColor" aria-hidden="true" />}
                {watchLabel(p, Boolean(video))}
              </To>
            )}
          </div>
        </div>
      </div>
      {p.sentence && <p className="m-0 px-4 pt-3 text-[15px] leading-snug text-stone-800" data-testid="card-sentence">{p.sentence}</p>}
      {(p.excerpt || p.note) && (
        <div className="px-4 pt-3">
          {p.excerpt && p.excerptLabel && <p className="m-0 text-xs font-semibold text-stone-600">Mentions · {p.excerptLabel}</p>}
          {p.excerpt && <p className="m-0 line-clamp-3 text-[15px] leading-snug text-stone-700">{highlightSnippet(p.excerpt)}</p>}
          {p.note && <p className="m-0 mt-1 text-sm text-stone-600">{p.note}</p>}
        </div>
      )}
      {/* One row when it fits. On a narrow card Follow drops to a second line, and its weekly email line and a signed-out
          reader's sign-in prompt open under it, so no button moves. Following a town turns on its weekly email: the line
          says so before the click (#5479). */}
      <div className="flex flex-wrap items-center gap-x-1 gap-y-2 px-2 py-2" data-testid="card-row">
        {/* With no decision record, the white button already opens the one page there is. */}
        {p.decisionUrl && (
          <To url={p.decisionUrl} className={action} label={`Details: ${p.headline}`}>
            <FileText size={16} aria-hidden="true" />
            Details
          </To>
        )}
        {p.decisionId && <SaveDecisionButton plain entry={{ id: p.decisionId, headline: p.headline, place: p.savedPlace ?? p.place, date: p.date ?? null }} />}
        {/* With no page of ours, what is shared is the government's own page for the meeting. */}
        {(url ?? p.meetingUrl) && <Share url={(url ?? p.meetingUrl)!} title={p.headline} />}
        {p.summary && (
          <button type="button" className={action} aria-expanded={open} aria-label={`Summary: ${p.headline}`} onClick={() => setOpen((v) => !v)}>
            <ChevronDown size={16} aria-hidden="true" className={`max-[419px]:hidden ${open ? 'rotate-180' : ''}`} />
            Summary
          </button>
        )}
        {p.placeId && p.townName && (
          <span className="ml-auto flex flex-wrap items-center gap-2 px-2 max-[639px]:ml-0 max-[639px]:w-full" data-testid="card-follow">
            <FollowTargetButton
              targetType="place"
              targetId={p.placeId}
              name={p.townName}
              stateCode={p.stateCode}
              label={`Follow ${p.townName}`}
              following={followed.has(p.placeId)}
              showCount={false}
              quiet
              inRow
            />
          </span>
        )}
      </div>
      {open && p.summary && (
        <div className="border-t border-stone-200 px-4 py-3" data-testid="card-summary">
          <AiSummaryLabel />
          <p className="m-0 mt-1 text-[15px] leading-snug text-stone-700">{p.summary}</p>
        </div>
      )}
    </article>
  )
}

// One decision in the feed (#5532, #5566, from the prototypes of 2026-12-28): the recording's picture with what it is, the
// headline, the place and date and the result with its vote over it; under it what was decided in a sentence, then what to do
// next. A meeting whose recording has no picture gets the town's own photo, or a drawing that says it is one.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { FileText, Landmark, Play, Share2 } from 'lucide-react'
import { fetchPlacePhoto } from '../../api/placePhoto'
import { highlightSnippet } from '../../lib/highlight'
import { formatTimestamp } from '../../lib/timestamp'
import { formatRelativeDate } from '../../utils/relativeDate'
import { storyPicture } from '../../utils/storyPictures'
import DateBadge from '../DateBadge'
import FollowTargetButton from '../FollowTargetButton'
import { SummaryLabel } from '../HeadlineSummary'
import MeetingThumbnail from '../MeetingThumbnail'
import { PlacePhotoCredit } from '../PlacePhotoHeader'
import SaveDecisionButton from '../SaveDecisionButton'
import StoryPicture, { PictureCredit } from '../StoryPicture'
import { outcomeTone } from '../../utils/decisionOutcome'
import { TONE_CLASS } from '../record/recordText'
import type { FeedPost } from './posts'

/** Past this many letters a headline is a size smaller on a phone, so the result and the button stay on the first screen (#5863). */
const LONG_HEADLINE = 90
const YT_ID = /^[A-Za-z0-9_-]{11}$/
const action = 'inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-2 min-[420px]:px-3 text-sm font-semibold text-stone-900 hover:bg-stone-100'
const external = (url: string) => /^https?:\/\//.test(url)
const ring = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white'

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

const PICTURE = 'absolute inset-0 [&>img]:h-full [&>img]:w-full [&>img]:object-cover'

/** The picture of a card whose recording has none: the town's own photo when we hold one, else a drawing for its subject. */
function useStill(p: FeedPost, wanted: boolean) {
  const [failed, setFailed] = useState(false)
  // The town page's key, so a photo already read isn't asked for again.
  const q = useQuery({ queryKey: ['place-photo', p.placeId], queryFn: () => fetchPlacePhoto(p.placeId!), enabled: wanted && Boolean(p.placeId), staleTime: 60 * 60_000, retry: 1 })
  if (!wanted || (p.placeId && q.isPending)) return null
  const photo = failed ? null : q.data?.photo
  return photo
    ? { picture: <img src={photo.image_url} alt="" loading="lazy" decoding="async" onError={() => setFailed(true)} />, credit: <PlacePhotoCredit photo={photo} /> }
    : {
        picture: <StoryPicture name={storyPicture({ title: p.headline, source_kind: 'decision', subject: p.subject })} sizes="(min-width: 900px) 840px, 100vw" />,
        // It looks like a photo, so the credit says first that it is not one.
        credit: <p>Picture: <PictureCredit /></p>,
      }
}

/** A meeting we hold only the agenda or minutes for (#5777): its day, its name and the link to the records, with no picture,
 *  because we have none of it. */
function RecordsOnly({ post: p }: { post: FeedPost }) {
  return (
    <div className="flex gap-3 px-4 pt-3" data-testid="card-records">
      <DateBadge date={p.date} />
      <div className="min-w-0 flex-1">
        <h3 className="m-0 text-base font-bold leading-snug text-stone-900">{p.headline}</h3>
        {(p.place || p.body) && (
          <p className="m-0 mt-0.5 text-sm text-stone-700" data-testid="card-where">
            {p.place && p.placeUrl ? (
              <Link to={p.placeUrl} className="relative -my-3 inline-flex min-h-[44px] items-center text-teal-800 underline underline-offset-2">{p.place}</Link>
            ) : p.place}
            {p.place && p.body && ' · '}
            {p.body}
          </p>
        )}
        {p.note && <p className="m-0 mt-0.5 text-sm text-stone-600">{p.note}</p>}
        {p.why && <p className="m-0 mt-1 text-sm font-semibold text-teal-800" data-testid="card-why">{p.why}</p>}
        {p.meetingUrl && (
          <To url={p.meetingUrl} label={`${watchLabel(p, false)}: ${p.headline}`} className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline underline-offset-2">
            {watchLabel(p, false)}
          </To>
        )}
      </div>
    </div>
  )
}

export default function FeedPostCard({ post: p, followed = NONE }: {
  post: FeedPost
  /** The ids of the places the reader follows, from the page's own list, so a card asks the server nothing. */
  followed?: ReadonlySet<string>
}) {
  const video = p.videoId && YT_ID.test(p.videoId) ? p.videoId : null
  const small = Boolean(p.recordsOnly) && !video
  const long = p.headline.length > LONG_HEADLINE
  const still = useStill(p, !video && !small)
  // Our own page for the record; a headline never links to the source site (#4912).
  const url = [p.meetingUrl, p.decisionUrl].find((u) => u && !external(u)) ?? null
  const rest = [p.body, p.date ? formatRelativeDate(p.date) : ''].filter(Boolean).join(' · ')
  // Our own record lists where each part of it came from, with the link to the government's page.
  const source = p.decisionUrl ?? url
  return (
    <article className="overflow-hidden rounded-2xl border border-stone-200 bg-white">
      {small ? <RecordsOnly post={p} /> : <>
      {/* The box keeps its height and grows when a long headline needs more. The words sit on their own dark ground, so they
          can be read over any picture. That ground is raised with a z-index and is not `relative`: the headline's hit area
          must be measured from the whole box, so a press anywhere on the picture opens the meeting. */}
      <div className="relative flex min-h-[270px] flex-col justify-end overflow-clip bg-[#134e4a] text-white min-[640px]:min-h-[250px]" data-testid="card-picture">
        {video ? <MeetingThumbnail fill videoId={video} alt="" /> : still && <span className={PICTURE} aria-hidden="true">{still.picture}</span>}
        <div className={`z-[1] bg-[linear-gradient(to_top,rgba(0,0,0,0.9),rgba(0,0,0,0.72)_calc(100%-56px),transparent)] px-4 pb-3 min-[640px]:pt-[60px] ${long ? 'pt-[36px]' : 'pt-[60px]'}`} data-testid="card-words">
          <p className="m-0 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[13px] font-bold">
            <span className="inline-flex items-center gap-1 rounded-md bg-[#0f766e] px-2 py-0.5 text-white" data-testid="card-badge">
              <Landmark size={13} aria-hidden="true" />
              Public meeting
            </span>
            {p.topic && <span className="text-stone-100" data-testid="card-topic">{p.topic}</span>}
          </p>
          <h3 className={`mt-1.5 font-display font-bold leading-snug text-white [text-wrap:balance] min-[640px]:text-2xl ${long ? 'text-lg' : 'text-xl'}`}>
            {url ? (
              // The whole picture opens the meeting: the link's hit area covers it, under the town and the button.
              <To url={url} className={`text-white no-underline after:absolute after:inset-0 after:content-[''] hover:underline ${ring}`}>{p.headline}</To>
            ) : (
              p.headline
            )}
          </h3>
          {(p.place || rest) && (
            <p className="m-0 mt-0.5 text-sm font-semibold text-stone-100" data-testid="card-where">
              {/* The link is 44 px tall for a thumb and takes a line's height, so the words stay close together. */}
              {p.place && p.placeUrl ? (
                <Link to={p.placeUrl} className={`relative -my-3 inline-flex min-h-[44px] items-center text-white underline underline-offset-2 ${ring}`}>{p.place}</Link>
              ) : p.place}
              {p.place && rest && ' · '}
              {rest}
            </p>
          )}
          <div className="mt-1.5 flex min-h-[44px] flex-wrap items-center gap-x-2.5 gap-y-1.5">
            {/* The site's own result colours (#5861). The word is always there. */}
            {p.outcome && <span className={`rounded-full px-3 py-0.5 text-sm font-bold ${TONE_CLASS[outcomeTone(p.outcome)]}`} data-testid="card-outcome">{p.outcome}</span>}
            {p.vote && <span className="text-[15px] font-bold text-white" data-testid="card-vote">{p.vote}</span>}
            {p.meetingUrl && (
              <To
                url={p.meetingUrl}
                label={`${watchLabel(p, Boolean(video))}: ${p.headline}`}
                className={`relative ml-auto inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-white px-4 text-sm font-bold text-[#115e59] no-underline hover:bg-teal-50 ${ring}`}
              >
                {video && <Play size={14} fill="currentColor" aria-hidden="true" />}
                {watchLabel(p, Boolean(video))}
              </To>
            )}
          </div>
        </div>
      </div>
      {still && <div className="px-4 pt-1 text-xs text-stone-600 [&_a]:underline [&_p]:m-0" data-testid="card-credit">{still.credit}</div>}
      {p.why && <p className="m-0 px-4 pt-2.5 text-sm font-semibold text-teal-800" data-testid="card-why">{p.why}</p>}
      {p.sentence && (
        <p className={`m-0 line-clamp-2 px-4 text-[15px] leading-snug text-stone-800 min-[640px]:line-clamp-3 ${p.why ? 'mt-1' : 'mt-2.5'}`} data-testid="card-sentence">
          <SummaryLabel /> {p.sentence}
        </p>
      )}
      </>}
      {(p.excerpt || p.note) && !small && (
        <div className="px-4 pt-2">
          {p.excerpt && p.excerptLabel && <p className="m-0 text-xs font-semibold text-stone-600">Mentions · {p.excerptLabel}</p>}
          {p.excerpt && <p className="m-0 line-clamp-3 text-[15px] leading-snug text-stone-700">{highlightSnippet(p.excerpt)}</p>}
          {p.note && <p className="m-0 mt-1 text-sm text-stone-600">{p.note}</p>}
        </div>
      )}
      {/* One row when it fits. Follow has its own line, and its weekly email line and a signed-out reader's sign-in prompt open
          under it, so no button moves. Following a town turns on its weekly email: the line says so before the click (#5479). */}
      <div className="flex flex-wrap items-center gap-x-1 gap-y-1 px-2 py-1" data-testid="card-row">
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
        {source && (
          <To url={source} className="ml-auto inline-flex min-h-[44px] items-center px-2 text-sm text-stone-700 underline underline-offset-2" label={`Source: ${video ? 'meeting recording' : 'meeting record'}, and how we read it: ${p.headline}`}>
            Source<span className="max-[559px]:hidden">: {video ? 'meeting recording' : 'meeting record'}</span>
          </To>
        )}
        {p.placeId && p.townName && (
          <span className="flex w-full flex-wrap items-center gap-2 px-2 pb-1" data-testid="card-follow">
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
    </article>
  )
}

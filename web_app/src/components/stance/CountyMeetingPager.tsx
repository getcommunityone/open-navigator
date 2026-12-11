import { useRef, useState, type KeyboardEvent, type TouchEvent } from 'react'
import { meetingPageHref } from '../../lib/meetingHref'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaceMeetings, type TopicPlaceMeeting } from '../../api/topics'
import { excerptAroundMark } from '../../lib/highlight'
import { swipeDirection } from '../../hooks/useSwipeNav'
import QuoteCard from './QuoteCard'
import { countyMeetingsSummary, pagerKeyStep, stepPage, wrapNext, type CountySides } from './countyPlaces'
import './CountyMeetingPager.css'

interface Props {
  /** `data-centers` or a topic id: the story's topic in the meetings endpoint's words. */
  topic: string | number
  stateCode: string
  countyName: string
  /** The place picked on the map when it is narrower than the county (a town's bubble): the summary and hint name it. */
  placeName?: string | null
  /** jurisdiction_ids of the governments in the county that have meetings on record (the map's rows). */
  placeIds: string[]
  /** What the story is about ("community health"), for the summary line. */
  subject?: string
  /** The county's published reading by side; none (or no side) → the summary gives only the meeting count. */
  sides?: CountySides | null
  /** Close the pager (the county is no longer picked). None → no Close button. */
  onClose?: () => void
  /** How many times the picked place was clicked again (#2450): each one moves to the next meeting, wrapping at the end. */
  advance?: number
  /** The map's "Click <place> again" hint, in the reader's words: `click`, `tap`, or none (no hint). */
  againVerb?: 'click' | 'tap' | null
}

const fmt = (n: number) => n.toLocaleString('en-US')
/** About six lines of the card's quote: the passage is cut at word edges around its first match. */
export const PAGER_EXCERPT_CHARS = 420

type ViewState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ok'; total: number; items: TopicPlaceMeeting[] }

interface ViewProps extends Omit<Props, 'topic' | 'placeIds'> {
  state: ViewState
  page: number
  onPage: (page: number) => void
}

/** The pager itself, given what was loaded: exported so its pages can be tested without a network. */
export function CountyMeetingPagerView({ stateCode, countyName, placeName = null, subject = 'this topic', sides, onClose, againVerb = null, state, page, onPage }: ViewProps) {
  const scope = placeName || countyName
  const touch = useRef<{ x: number; y: number; t: number } | null>(null)
  const items = state.kind === 'ok' ? state.items : []
  const count = items.length
  const at = Math.min(page, Math.max(0, count - 1))
  const go = (step: -1 | 1) => {
    const next = stepPage(at, count, step)
    if (next !== at) onPage(next)
  }
  const onKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    const step = pagerKeyStep(e.key)
    if (step == null || count < 2) return
    // The map's own arrow keys must not also move between counties.
    e.preventDefault()
    e.stopPropagation()
    go(step)
  }
  const onTouchStart = (e: TouchEvent<HTMLElement>) => {
    const t = e.touches[0]
    touch.current = e.touches.length === 1 && t ? { x: t.clientX, y: t.clientY, t: e.timeStamp } : null
  }
  const onTouchEnd = (e: TouchEvent<HTMLElement>) => {
    const s = touch.current
    const t = e.changedTouches[0]
    touch.current = null
    if (!s || !t || count < 2) return
    const dir = swipeDirection(t.clientX - s.x, t.clientY - s.y, e.timeStamp - s.t)
    if (dir) go(dir === 'next' ? 1 : -1)
  }

  let body
  if (state.kind === 'loading') body = <p className="stance-note" role="status">Loading meetings in {scope}…</p>
  else if (state.kind === 'error') body = <p className="stance-note" role="status">Meetings in {scope} could not be loaded.</p>
  else if (count === 0) body = <p className="stance-note" role="status">No meetings on {subject} on record in {scope}.</p>
  else {
    const m = items[at]!
    const internal = Boolean(m.url?.startsWith('/'))
    const place = [m.jurisdiction_name, stateCode].filter(Boolean).join(', ')
    const speaker = (m.speaker_label ?? '').trim() || null
    // The card names the place at the top: the county, then the government whose meeting this is when it isn't the county's.
    const heading = [countyName, m.jurisdiction_name && m.jurisdiction_name !== countyName ? m.jurisdiction_name : null].filter(Boolean).join(' · ')
    body = (
      <>
        <h4 className="county-pager-place">{heading}</h4>
        <p className="county-pager-summary" data-testid="county-pager-summary">
          {countyMeetingsSummary(scope, Math.max(state.total, count), count, subject, placeName ? null : sides)}
        </p>
        <QuoteCard
          key={m.meeting_id}
          className="county-pager-card"
          place={place || countyName}
          date={m.meeting_date}
          // A longer verbatim passage than the hover card's, clamped to about six lines by the pager's CSS.
          quote={excerptAroundMark(m.snippet ?? '', PAGER_EXCERPT_CHARS)}
          meeting={m.meeting_title}
          speakerName={speaker}
          role={speaker ? (m.speaker_role ?? null) : null}
          videoId={m.youtube_id ?? null}
          startSeconds={m.start_seconds ?? null}
          url={internal ? null : m.url}
          inlineVideo="click"
          speakerFirst
          analysisUrl={internal ? m.url : meetingPageHref({ youtubeId: m.youtube_id, url: m.url, startSeconds: m.start_seconds })}
        >
          {m.url && !internal && (
            <p className="qcard-analysis">
              <a href={m.url} target="_blank" rel="noopener noreferrer">
                Open the recording ↗
              </a>
            </p>
          )}
        </QuoteCard>
        {count > 1 && againVerb && (
          <p className="county-pager-hint" data-testid="county-pager-hint">
            {againVerb === 'tap' ? 'Tap' : 'Click'} {scope} again for the next meeting ({fmt(at + 1)} of {fmt(count)})
          </p>
        )}
        {count > 1 && (
          <div className="county-pager-nav">
            <button type="button" className="county-pager-btn" aria-label="Previous meeting" disabled={at === 0} onClick={() => go(-1)}>
              <span aria-hidden="true">‹</span>
            </button>
            <span className="county-pager-pos" aria-live="polite" aria-atomic="true">
              {fmt(at + 1)} of {fmt(count)}
            </span>
            <button type="button" className="county-pager-btn" aria-label="Next meeting" disabled={at === count - 1} onClick={() => go(1)}>
              <span aria-hidden="true">›</span>
            </button>
          </div>
        )}
      </>
    )
  }

  return (
    <section
      className="county-pager"
      data-testid="county-meeting-pager"
      aria-label={`Meetings in ${scope}`}
      // One tab stop for the arrow keys; the buttons inside are their own stops.
      tabIndex={0}
      // The story's own swipe (next screen) leaves the pager alone; the pager pages on a sideways swipe instead.
      data-swipe-ignore=""
      onKeyDown={onKeyDown}
      onTouchStart={onTouchStart}
      onTouchEnd={onTouchEnd}
    >
      {onClose && (
        <button type="button" className="map-hover-close county-pager-close" aria-label={`Close the meetings in ${scope}`} onClick={onClose}>
          <span aria-hidden="true">×</span>
        </button>
      )}
      {body}
    </section>
  )
}

/**
 * The picked county's meetings as a paged video card (#2450, replacing the long list of #1894): one meeting per page, with
 * the recording's real YouTube thumbnail (play in place) when it has one, the place, date, title and the verbatim matched
 * passage. Mounted only once a county is picked, so nothing is fetched until then. Loading, error and empty are said in words.
 */
export default function CountyMeetingPager({ topic, placeIds, advance = 0, ...rest }: Props) {
  const [page, setPage] = useState(0)
  // Each further click on the picked place (a new `advance`) moves one meeting on, wrapping to the first after the last.
  const [seen, setSeen] = useState(advance)
  const q = useQuery({
    queryKey: ['county-meetings', topic, rest.stateCode, placeIds.join(',')],
    queryFn: () => fetchTopicPlaceMeetings(topic, rest.stateCode, placeIds),
    staleTime: 5 * 60_000,
    retry: 1,
    enabled: placeIds.length > 0,
  })
  const state: ViewState =
    placeIds.length === 0
      ? { kind: 'ok', total: 0, items: [] }
      : q.isPending
        ? { kind: 'loading' }
        : q.isError || !q.data?.available
          ? { kind: 'error' }
          : { kind: 'ok', total: q.data.total, items: q.data.items }
  if (advance !== seen) {
    setSeen(advance)
    if (state.kind === 'ok' && state.items.length > 1) setPage(wrapNext(Math.min(page, state.items.length - 1), state.items.length))
  }
  return <CountyMeetingPagerView {...rest} state={state} page={page} onPage={setPage} />
}

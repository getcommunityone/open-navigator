import { useCallback, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { internalMeetingUrl } from '../../lib/meetingHref'
import { hasQuoteText } from '../../lib/highlight'
import type { Stance } from '../../utils/boxSplit'
import MeetingVideoModal, { type MeetingVideo } from './MeetingVideoModal'
import { passageLink, passageVideo, watchLabel } from './passages'
import QuoteCard from './QuoteCard'
import IsThisYou from './IsThisYou'

/** One verbatim passage from a recorded public meeting. */
export interface Passage {
  quote: string
  /** "Audra T." (#1036): first name + last initial, or first name only; null when no name was heard. */
  speakerName?: string | null
  speakerRole?: string | null
  jurisdictionName: string
  meetingDate?: string | null
  videoUrl?: string | null
  startSeconds?: number | null
  /** The item the words were about (a decision's headline), shown when the quote alone does not say. */
  about?: string | null
  /** The served comment's id (`public_comment_id`), when the quote has one: it shows "Is this you?" (#1064). */
  commentId?: string | null
}

export interface Sides {
  for: Passage[]
  against: Passage[]
}

const SHOWN = 2

/**
 * One side's quotes: each with who said it, where, when, and a control that plays the recording in the page (#1676): at
 * the quote's second when it is on record, from the start of the meeting when it is not. `side` is the stance the column
 * holds, shown on the player's card.
 */
export function SideColumn({ title, items, side = null }: { title: string; items: Passage[]; side?: Stance | null }) {
  const [all, setAll] = useState(false)
  const [playing, setPlaying] = useState<MeetingVideo | null>(null)
  const opener = useRef<HTMLButtonElement | null>(null)
  // Stable, so the player's effect (focus, key handlers) doesn't re-run when the column re-renders while it is open.
  const closeVideo = useCallback(() => {
    setPlaying(null)
    opener.current?.focus()
  }, [])
  const shown = all ? items : items.slice(0, SHOWN)
  const sideClass = side === 'for' ? ' stance-side--for' : side === 'against' ? ' stance-side--against' : ''
  return (
    <div className={`stance-side${sideClass}`} data-side={side ?? undefined}>
      <p className="stance-side-title">
        {side === 'for' || side === 'against' ? <span className="stance-side-dot" aria-hidden="true" /> : null}
        {title}
      </p>
      <ul className="stance-side-list">
        {shown.map((p, i) => {
          const href = passageLink(p)
          const video = passageVideo(p, side)
          return (
            <li key={`${p.jurisdictionName}-${p.meetingDate ?? ''}-${i}`}>
              {/* One speaker card on every surface (#1675): quote, role and position chips, name · place · date, then the
                  watch button (#1676). */}
              <QuoteCard
                variant="header"
                className="qcard--list"
                place={p.jurisdictionName}
                date={p.meetingDate}
                quote={hasQuoteText(p.quote) ? p.quote : ''}
                side={side}
                speakerName={p.speakerName}
                role={p.speakerRole}
                item={p.about}
              >
                {video ? (
                  <button
                    type="button"
                    className="stance-watch-btn"
                    onClick={(e) => {
                      opener.current = e.currentTarget
                      setPlaying(video)
                    }}
                  >
                    <span aria-hidden="true">▶</span> {watchLabel(p)}
                  </button>
                ) : href ? (
                  internalMeetingUrl(href) ? (
                    <Link className="stance-watch-btn" to={internalMeetingUrl(href) as string}>
                      <span aria-hidden="true">▶</span> {watchLabel(p)}
                    </Link>
                  ) : (
                    <a className="stance-watch-btn" href={href} target="_blank" rel="noopener noreferrer">
                      <span aria-hidden="true">▶</span> {watchLabel(p)}
                    </a>
                  )
                ) : null}
                {p.commentId ? <IsThisYou commentId={p.commentId} /> : null}
              </QuoteCard>
            </li>
          )
        })}
      </ul>
      {items.length > SHOWN && (
        <button type="button" className="folio-link-btn" aria-expanded={all} onClick={() => setAll((a) => !a)}>
          {all ? 'Show fewer' : `Show ${items.length - SHOWN} more`}
        </button>
      )}
      <MeetingVideoModal video={playing} onClose={closeVideo} />
    </div>
  )
}

/**
 * What was said for and against, as verbatim quotes from public meetings. Renders nothing unless both sides have at least one
 * real passage: there is no placeholder text.
 */
export default function SidesBlock({ sides }: { sides: Sides | undefined }) {
  if (!sides || sides.for.length === 0 || sides.against.length === 0) return null
  return (
    <div className="stance-sides" data-testid="stance-sides" data-lenis-prevent>
      <SideColumn title="What was said for" items={sides.for} side="for" />
      <SideColumn title="What was said against" items={sides.against} side="against" />
    </div>
  )
}

import { useCallback, useRef, useState } from 'react'
import { hasQuoteText } from '../../lib/highlight'
import type { Stance } from '../../utils/boxSplit'
import MeetingVideoModal, { type MeetingVideo } from './MeetingVideoModal'
import { passageLink, passageVideo, watchLabel } from './passages'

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
  return (
    <div className="stance-side">
      <p className="stance-side-title">{title}</p>
      <ul className="stance-side-list">
        {shown.map((p, i) => {
          const href = passageLink(p)
          const video = passageVideo(p, side)
          const who = [p.speakerName, p.speakerRole, p.jurisdictionName, p.meetingDate].filter(Boolean).join(' · ')
          return (
            <li key={`${p.jurisdictionName}-${p.meetingDate ?? ''}-${i}`}>
              {hasQuoteText(p.quote) && <blockquote>“{p.quote}”</blockquote>}
              <p className="stance-side-who">
                {p.about && <span className="stance-side-about">On: {p.about} · </span>}
                {who}
                {!video && href && (
                  <>
                    {' · '}
                    <a href={href} target="_blank" rel="noopener noreferrer">
                      {watchLabel(p)}
                    </a>
                  </>
                )}
              </p>
              {video && (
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
              )}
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

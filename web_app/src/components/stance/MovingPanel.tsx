import { useCallback, useRef, useState } from 'react'
import { useTopicMoving } from '../../hooks/useTopicMoving'
import { highlightSnippet } from '../../lib/highlight'
import MeetingVideoModal, { type MeetingVideo } from './MeetingVideoModal'
import { movingVideo } from './movingVideo'
import { MOVING_STATUS_LABEL, MOVING_STATUS_NOTE } from '../../utils/topicMoving'
import './MovingPanel.css'

interface Props {
  topic: string
  stateCode?: string | null
  /** The scope label, matching the page's filter ("National", "California"). */
  scopeLabel: string
  subject: string
}

const FIRST_ITEMS = 6
const fmt = (n: number) => n.toLocaleString('en-US')
const day = (iso: string | null) =>
  iso ? new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : ''

/**
 * Where a topic is moving (#2182): the places active on it in the last weeks, strongest status first. Each place shows
 * what its status rests on, its latest meeting's passage (match evidence) and a link to that meeting. Built from our
 * own meetings only.
 */
export default function MovingPanel({ topic, stateCode, scopeLabel, subject }: Props) {
  const q = useTopicMoving(topic, stateCode)
  const [showAll, setShowAll] = useState(false)
  // #2462: a YouTube recording plays in the page's video preview, like the other cards; focus returns to its button.
  const [playing, setPlaying] = useState<MeetingVideo | null>(null)
  const opener = useRef<HTMLButtonElement | null>(null)
  const closeVideo = useCallback(() => {
    setPlaying(null)
    opener.current?.focus()
  }, [])
  const title = (
    <p className="sc-h">
      Where {subject} is moving · {scopeLabel}
    </p>
  )
  if (q.isLoading) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">Loading where it&apos;s moving…</p>
      </div>
    )
  }
  if (q.isError || !q.data) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note">Where it&apos;s moving could not be loaded right now.</p>
      </div>
    )
  }
  const d = q.data
  if (!d.available || d.total_places === 0) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">No meeting on {subject} in {scopeLabel === 'National' ? 'the country' : scopeLabel} in the last {fmt(d.days)} days in our records.</p>
      </div>
    )
  }
  const items = showAll ? d.places : d.places.slice(0, FIRST_ITEMS)
  return (
    <div className="sc-block mv">
      {title}
      <p className="sc-note">
        {fmt(d.places.length)} of {fmt(d.total_places)} places shown, last {fmt(d.days)} days.
      </p>
      <ol className="mv-list" data-testid="moving-places">
        {items.map((p) => (
          <li key={`${p.state_code}-${p.jurisdiction_name}`} className="mv-item">
            <p className="mv-head">
              <span className="mv-place">
                {p.jurisdiction_name}
                {p.state ? `, ${p.state}` : ''}
              </span>
              <span className={`mv-tag mv-tag--${p.status}`}>{MOVING_STATUS_LABEL[p.status]}</span>
            </p>
            <p className="mv-meta">
              {day(p.latest_date)} · {fmt(p.meetings)} {p.meetings === 1 ? 'meeting' : 'meetings'}
              {p.title ? ` · ${p.title}` : ''}
            </p>
            <p className="mv-basis">{p.status_basis}</p>
            {p.evidence_passage && <blockquote className="mv-quote">“{highlightSnippet(p.evidence_passage)}”</blockquote>}
            {(() => {
              const video = movingVideo(p, day(p.latest_date))
              if (video)
                return (
                  <button
                    type="button"
                    className="mv-go mv-go-btn"
                    onClick={(e) => {
                      opener.current = e.currentTarget
                      setPlaying(video)
                    }}
                  >
                    <span aria-hidden="true">▶</span> Watch the meeting
                  </button>
                )
              return p.source_url ? (
                <a className="mv-go" href={p.source_url} target="_blank" rel="noopener noreferrer">
                  Watch the meeting ↗
                </a>
              ) : null
            })()}
          </li>
        ))}
      </ol>
      {d.places.length > FIRST_ITEMS && (
        <button type="button" className="lm-chip" onClick={() => setShowAll((v) => !v)}>
          {showAll ? 'Show fewer' : `Show all ${fmt(d.places.length)}`}
        </button>
      )}
      <p className="sc-note">{MOVING_STATUS_NOTE}</p>
      <MeetingVideoModal video={playing} onClose={closeVideo} />
    </div>
  )
}

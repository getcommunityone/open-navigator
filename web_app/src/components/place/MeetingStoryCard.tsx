import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import type { MeetingCard } from '../../api/meetings'
import { youtubeThumbnail } from '../../lib/youtubeThumbnail'
import { outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { meetingHref, NOT_ANALYZED } from '../../utils/whatsNewCard'
import { KindTag } from './StoryCard'
import './StoryCard.css'

/** "Tue, Dec 15": the day a meeting was held. */
const meetingDay = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' })

const REASONS = { split_vote: 'Split vote', both_sides: 'Views for and against' } as const

/** A YouTube id is 11 characters; other sources' ids have no picture at YouTube. */
const thumbnail = (videoId: string | null) => (videoId && /^[\w-]{11}$/.test(videoId) ? youtubeThumbnail(videoId) : null)

/** One meeting in the Top stories card's design, with its recording's own picture. */
function MeetingStoryCard({ meeting: m, national, index }: { meeting: MeetingCard; national: boolean; index: number }) {
  const href = meetingHref(m)
  const d = m.lead_decision ?? null
  const name = m.title || 'Untitled meeting'
  const title = d ? plainDecisionTitle(d.decision_headline, d.decision_statement) : name
  const where = [national ? [m.city || m.jurisdiction, m.state_code].filter(Boolean).join(', ') : null, d ? name : null, m.date ? meetingDay(m.date) : null]
    .filter(Boolean)
    .join(' · ')
  const outcome = outcomeLabel(d?.outcome)
  const votes = d && d.yes != null && d.no != null && d.yes + d.no > 0 ? `${d.yes}–${d.no}` : null
  const picture = thumbnail(m.video_id)
  const count = m.decision_count > 1 ? `1 of ${m.decision_count} decisions` : null
  return (
    <li className="min-w-0">
      <article
        className={href ? 'story-card story-card--linked' : 'story-card'}
        style={{ '--i': index } as CSSProperties}
        data-testid="meeting-story-card"
      >
        {/* Recordings often burn their own name banner along the bottom, which would sit under the chips: crop it off. */}
        {picture && (
          <img src={picture} alt="" loading="lazy" className="story-card__picture aspect-video object-cover" style={{ transform: 'scale(1.32)', transformOrigin: 'center top' }} />
        )}
        <div className="story-card__scrim" aria-hidden="true" />
        <div className="story-card__text">
          <KindTag kind="meeting" subject={d?.primary_theme} />
          <h3 className="story-card__title">
            {href ? (href.startsWith('http') ? <a href={href}>{title}</a> : <Link to={href}>{title}</Link>) : title}
          </h3>
          {where && <p className="story-card__subtitle">{where}</p>}
          <div className="story-card__meta">
            <p className="story-card__outcome">
              {outcome && <span className={`story-card__chip story-card__chip--${outcomeTone(d?.outcome)}`}>{outcome}</span>}
              {votes && <span>{votes} vote</span>}
              {d?.reason && <span>{REASONS[d.reason]}</span>}
              {count && <span>{count}</span>}
              {!m.analyzed && <span>{NOT_ANALYZED}</span>}
            </p>
          </div>
        </div>
      </article>
    </li>
  )
}

export default function MeetingStoryGrid({ meetings, national }: { meetings: MeetingCard[]; national: boolean }) {
  return (
    <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {meetings.map((m, i) => (
        <MeetingStoryCard key={m.meeting_id ?? m.video_id ?? i} meeting={m} national={national} index={i} />
      ))}
    </ul>
  )
}

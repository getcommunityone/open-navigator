import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import type { EditionLine } from '../../api/editions'
import type { NewsItem } from '../../api/news'
import { themeLabel } from '../../lib/themeLabel'
import { formatDecisionTooltip, outcomeTone, useMeetingHeadline } from '../../hooks/useMeetingHeadline'
import { storyPicture } from '../../utils/storyPictures'
import { formatRelativeDate } from '../../utils/relativeDate'
import { cardTitle, storyLink } from '../../utils/townFront'
import StoryPicture, { PictureCredit } from '../StoryPicture'
import './StoryCard.css'

const shortDate = (iso: string) => formatRelativeDate(iso)

/** One story: its picture, with its subject, headline and who, what and when over it (#4369). Every word is the record's. */
export default function StoryCard({ line, rollup, index, sizes }: {
  line: EditionLine
  /** A county's edition: name the place each story comes from. */
  rollup: boolean
  /** Its turn to fade in. */
  index: number
  sizes: string
}) {
  const link = storyLink(line)
  const isMeeting = line.source_kind !== 'decision'
  const meetingDecision = useMeetingHeadline(isMeeting ? line.source_id : null, isMeeting)
  const d = meetingDecision.data ?? null

  const effectiveOutcome = d?.outcome ?? line.outcome
  const yes = d?.vote_tally?.yes ?? line.votes_yes
  const no = d?.vote_tally?.no ?? line.votes_no
  const votes = yes != null && no != null ? `${yes}–${no}` : null
  const tone = outcomeTone(effectiveOutcome)
  const titleClass = tone === 'approved' ? 'story-card__title story-card__title--approved' : tone === 'denied' ? 'story-card__title story-card__title--denied' : 'story-card__title'
  const cleanFallbackTitle = cardTitle(line).replace(/\bCommitteet\b/gi, 'Committee')
  const titleText = d?.headline ?? cleanFallbackTitle
  const meetingLabel = d?.headline ? (line.body_name || cleanFallbackTitle) : null
  const tooltip = d ? formatDecisionTooltip(d) : undefined
  const decisionNote = line.decision_count && line.decision_count > 1 ? `${line.decision_count} decisions` : null
  const meta = [rollup ? line.from_name : null, !meetingLabel ? line.body_name : null, effectiveOutcome, votes, decisionNote, line.occurred_on ? shortDate(line.occurred_on) : null]
  const kicker = d?.primary_theme ? d.primary_theme : line.source_kind === 'decision' ? (themeLabel(line.subject) ?? 'Decision') : 'Public meeting'
  return (
    <article className={link ? 'story-card story-card--linked' : 'story-card'} style={{ '--i': index } as CSSProperties}>
      <StoryPicture name={storyPicture(line)} className="story-card__picture" sizes={sizes} />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <p className="story-card__kicker">{kicker}</p>
        <h3 className={titleClass} title={tooltip}>
          {link ? <Link to={link} title={tooltip}>{titleText}</Link> : titleText}
        </h3>
        {meetingLabel && <p className="story-card__subtitle" data-testid="story-card-meeting-name">{meetingLabel}</p>}
        {d && ((d.approvedCount ?? 0) + (d.deniedCount ?? 0) + (d.otherCount ?? 0) > 0) && (
          <div className="mt-auto pt-2 flex flex-wrap items-center gap-1" data-testid="story-card-outcome-pips" aria-label={`${d.deniedCount ?? 0} denied, ${d.approvedCount ?? 0} approved, ${d.otherCount ?? 0} other decisions in this meeting`}>
            {Array.from({ length: Math.min(d.deniedCount ?? 0, 12) }).map((_, i) => (
              <span key={`d-${i}`} className="h-2.5 w-2.5 rounded-[1px] bg-[#ef4444]" aria-hidden="true" />
            ))}
            {Array.from({ length: Math.min(d.approvedCount ?? 0, 12) }).map((_, i) => (
              <span key={`a-${i}`} className="h-2.5 w-2.5 rounded-[1px] bg-[#22c55e]" aria-hidden="true" />
            ))}
            {Array.from({ length: Math.min(d.otherCount ?? 0, 12) }).map((_, i) => (
              <span key={`o-${i}`} className="h-2.5 w-2.5 rounded-[1px] bg-stone-400" aria-hidden="true" />
            ))}
            <span className="ml-1.5 text-[11px] font-medium text-white/85">
              {[
                (d.deniedCount ?? 0) > 0 ? `${d.deniedCount} denied` : null,
                (d.approvedCount ?? 0) > 0 ? `${d.approvedCount} approved` : null,
                (d.otherCount ?? 0) > 0 ? `${d.otherCount} other` : null,
              ].filter(Boolean).join(', ')}
            </span>
          </div>
        )}
        <p className={d && ((d.approvedCount ?? 0) + (d.deniedCount ?? 0) + (d.otherCount ?? 0) > 0) ? 'story-card__meta !mt-1 !pt-0' : 'story-card__meta'}>{meta.filter(Boolean).join(' • ')}</p>
      </div>
      {/* Bottom right, like a town photo's credit (#4788). It sits over the card's link, when there is one, so both of its links work. */}
      <p className="story-card__credit" data-testid="story-picture-credit">
        <PictureCredit />
      </p>
    </article>
  )
}

/** One news story in the TopStories hero grid, styled like StoryCard with a distinct amber NEWS kicker (#5053). */
export function NewsStoryCard({ item, kicker = 'News', index, sizes }: {
  item: NewsItem
  kicker?: string
  index: number
  sizes: string
}) {
  const pub = (item.publisher || '').trim() || null
  const date = item.story_at ? shortDate(item.story_at.slice(0, 10)) : null
  const meta = [pub, item.author ? `By ${item.author}` : null, date].filter(Boolean).join(' • ')
  const pic = storyPicture({ title: item.title, source_kind: 'meeting', subject: null })
  return (
    <article className="story-card story-card--linked" style={{ '--i': index } as CSSProperties} data-testid="top-story-news-card">
      <StoryPicture name={pic} className="story-card__picture" sizes={sizes} />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <p className="story-card__kicker story-card__kicker--news">{kicker}</p>
        <h3 className="story-card__title">
          <Link to={`/news/${item.news_story_id}`}>{item.title}</Link>
        </h3>
        <p className="story-card__meta">{meta}</p>
      </div>
      <p className="story-card__credit" data-testid="story-picture-credit">
        <PictureCredit />
      </p>
    </article>
  )
}

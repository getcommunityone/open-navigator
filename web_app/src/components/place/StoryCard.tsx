import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import type { EditionLine } from '../../api/editions'
import { themeLabel } from '../../lib/themeLabel'
import { storyPicture } from '../../utils/storyPictures'
import { cardTitle, storyLink } from '../../utils/townFront'
import StoryPicture, { PictureCredit } from '../StoryPicture'
import './StoryCard.css'

const shortDate = (iso: string) =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })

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
  const votes = line.votes_yes != null && line.votes_no != null ? `${line.votes_yes}–${line.votes_no}` : null
  const meta = [rollup ? line.from_name : null, line.body_name, line.outcome, votes, line.occurred_on ? shortDate(line.occurred_on) : null]
  const kicker = line.source_kind === 'decision' ? (themeLabel(line.subject) ?? 'Decision') : 'Public meeting'
  const title = cardTitle(line)
  return (
    <article className="story-card" style={{ '--i': index } as CSSProperties}>
      <StoryPicture name={storyPicture(line)} className="story-card__picture" sizes={sizes} />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <p className="story-card__kicker">{kicker}</p>
        <h3 className="story-card__title">
          {link.internal ? (
            <Link to={link.to}>{title}</Link>
          ) : (
            <a href={link.to} target="_blank" rel="noopener noreferrer">
              {title}
            </a>
          )}
        </h3>
        <p className="story-card__meta">{meta.filter(Boolean).join(' • ')}</p>
      </div>
      {/* Bottom right, like a town photo's credit (#4788). It sits over the card's link, so both of its links work. */}
      <p className="story-card__credit" data-testid="story-picture-credit">
        <PictureCredit />
      </p>
    </article>
  )
}

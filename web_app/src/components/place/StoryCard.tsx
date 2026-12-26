import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { BuildingLibraryIcon, NewspaperIcon } from '@heroicons/react/24/outline'
import type { EditionLine } from '../../api/editions'
import type { NewsItem } from '../../api/news'
import { themeLabel } from '../../lib/themeLabel'
import { formatDecisionTooltip, useMeetingHeadline } from '../../hooks/useMeetingHeadline'
import { outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { pickDistinctPicture, storyPicture, type StoryPictureName } from '../../utils/storyPictures'
import { formatRelativeDate } from '../../utils/relativeDate'
import { cardTitle, storyLink } from '../../utils/townFront'
import StoryPicture, { PictureCredit } from '../StoryPicture'
import './StoryCard.css'

const shortDate = (iso: string) => formatRelativeDate(iso)

/** "Tue, Dec 15": the day a meeting was held. */
const meetingDay = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' })

/** What the card is, before anything else on it: a public meeting or a news story (#5093). */
export function KindTag({ kind, subject }: { kind: 'meeting' | 'news'; subject?: string | null }) {
  const Icon = kind === 'news' ? NewspaperIcon : BuildingLibraryIcon
  return (
    <p className="story-card__kicker">
      <span className={`story-card__tag story-card__tag--${kind}`} data-testid="story-card-kind">
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{kind === 'news' ? 'News' : 'Public meeting'}</span>
      </span>
      {subject && <span className="story-card__subject">{subject}</span>}
    </p>
  )
}

/** One story: its picture, with its subject, headline and who, what and when over it (#4369). Every word is the record's. */
export default function StoryCard({ line, rollup, index, sizes, avoidPictures }: {
  line: EditionLine
  /** A county's edition: name the place each story comes from. */
  rollup: boolean
  /** Its turn to fade in. */
  index: number
  sizes: string
  /** Pictures already used by earlier cards in the same row (#5346). */
  avoidPictures?: ReadonlySet<StoryPictureName>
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
  const outcome = outcomeLabel(effectiveOutcome)
  const meetingTitle = cardTitle(line).replace(/\bCommitteet\b/gi, 'Committee')
  const titleText = d?.headline
    ? plainDecisionTitle(d.headline, d.decision_statement)
    : isMeeting
      ? meetingTitle
      : plainDecisionTitle(meetingTitle, line.summary)
  // The meeting's name, unless the title already is it.
  const body = d?.headline ? line.body_name || meetingTitle : line.body_name
  const meetingName = body && !titleText.toLowerCase().includes(body.toLowerCase()) ? body : null
  const where = [rollup ? line.from_name : null, meetingName, line.occurred_on ? meetingDay(line.occurred_on) : null].filter(Boolean).join(' · ')
  const tooltip = d ? formatDecisionTooltip(d) : undefined
  const counts = [
    { key: 'denied', n: d?.deniedCount ?? 0, words: 'denied' },
    { key: 'approved', n: d?.approvedCount ?? 0, words: 'approved' },
    { key: 'held', n: d?.heldCount ?? 0, words: 'on hold' },
    { key: 'neutral', n: d?.otherCount ?? 0, words: 'other' },
  ].filter((c) => c.n > 0)
  const total = counts.reduce((sum, c) => sum + c.n, 0)
  const theme = d?.primary_theme ?? (line.source_kind === 'decision' ? themeLabel(line.subject) : null)
  // The decision's own words choose the picture, so two meetings don't share one courtroom (#5093, #5346).
  const basePicture = storyPicture(d?.headline ? { title: d.headline, source_kind: line.source_kind, subject: d.primary_theme } : line)
  const picture = avoidPictures ? pickDistinctPicture(basePicture, avoidPictures) : basePicture
  return (
    <article className={link ? 'story-card story-card--linked' : 'story-card'} style={{ '--i': index } as CSSProperties}>
      <StoryPicture name={picture} className="story-card__picture" sizes={sizes} />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <KindTag kind="meeting" subject={theme} />
        <h3 className="story-card__title" title={tooltip}>
          {link ? <Link to={link} title={tooltip}>{titleText}</Link> : titleText}
        </h3>
        {where && <p className="story-card__subtitle" data-testid="story-card-meeting-name">{where}</p>}
        <div className="story-card__meta">
          {(outcome || votes) && (
            <p className="story-card__outcome">
              {outcome && <span className={`story-card__chip story-card__chip--${tone}`} data-testid="story-card-outcome">{outcome}</span>}
              {votes && <span>{votes} vote</span>}
            </p>
          )}
          {total > 1 && (
            <p className="story-card__counts" data-testid="story-card-outcome-pips">
              <span className="story-card__pips" aria-hidden="true">
                {counts.flatMap((c) =>
                  Array.from({ length: Math.min(c.n, 12) }, (_, i) => <span key={`${c.key}-${i}`} className={`story-card__pip story-card__pip--${c.key}`} />),
                )}
              </span>
              <span>{total} decisions: {counts.map((c) => `${c.n} ${c.words}`).join(', ')}</span>
            </p>
          )}
        </div>
      </div>
      {/* Bottom right, like a town photo's credit (#4788). It sits over the card's link, when there is one, so both of its links work. */}
      <p className="story-card__credit" data-testid="story-picture-credit">
        <PictureCredit />
      </p>
    </article>
  )
}

/** One news story in the TopStories hero grid, styled like StoryCard with a distinct amber NEWS kicker (#5053). */
export function NewsStoryCard({ item, kicker = 'News', index, sizes, picture }: {
  item: NewsItem
  kicker?: string
  index: number
  sizes: string
  /** Pre-selected picture so sibling cards don't repeat the same image (#5346). */
  picture?: StoryPictureName
}) {
  const pub = (item.publisher || '').trim() || null
  const date = item.story_at ? shortDate(item.story_at.slice(0, 10)) : null
  const meta = [pub, item.author ? `By ${item.author}` : null, date].filter(Boolean).join(' • ')
  const pic = picture ?? storyPicture({ title: item.title, source_kind: 'meeting', subject: null })
  return (
    <article className="story-card story-card--linked" style={{ '--i': index } as CSSProperties} data-testid="top-story-news-card">
      <StoryPicture name={pic} className="story-card__picture" sizes={sizes} />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <KindTag kind="news" subject={kicker === 'News' ? null : kicker} />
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

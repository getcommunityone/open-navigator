import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { TopicDecision, TopicMeeting } from '../../api/topics'
import { hasQuoteText, highlightSnippet } from '../../lib/highlight'
import { commentersLine, decisionPeopleLines, positionChips, speakerLine } from '../../utils/saidCards'
import { pickDisplay } from '../../utils/displayFit'
import { quoteWatchUrl } from '../../lib/youtubeEmbed'
import { internalMeetingUrl, meetingPageHref } from '../../lib/meetingHref'

const fmtDate = (d?: string | null) => {
  if (!d) return null
  const t = new Date(`${d.slice(0, 10)}T12:00:00`)
  return Number.isNaN(t.getTime()) ? null : t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

/** An in-app path opens in place; a recording opens in a new tab. */
function AnyLink({ href, className, children, label }: { href: string; className?: string; children: ReactNode; label?: string }) {
  return href.startsWith('/') ? (
    <Link to={href} className={className} aria-label={label}>
      {children}
    </Link>
  ) : (
    <a href={href} target="_blank" rel="noopener noreferrer" className={className} aria-label={label}>
      {children}
    </a>
  )
}

/**
 * One "What was said" card (#1293): the meeting (its name and date are the link, and the whole card is the tap target, to the
 * recording or else the meeting page), the verbatim passage with the matched words marked, who said it as served (or
 * "Speaker not identified"), the named commenters on the topic, and the position chips from the meeting's AI reading.
 */
export function SaidQuoteCard({ m, slug }: { m: TopicMeeting; slug: string }) {
  const date = fmtDate(m.date)
  const linkText = [m.title ?? 'Meeting', date].filter(Boolean).join(' · ')
  // #2547: at the quoted moment when the captions are timed.
  const watch = quoteWatchUrl(m.video_url, m.start_seconds, m.youtube_id)
  // #3069: the headline opens our meeting page; the recording is the secondary link below.
  const primary = meetingPageHref({ url: m.meeting_url, videoId: m.video_id, youtubeId: m.youtube_id, startSeconds: m.start_seconds }) ?? internalMeetingUrl(m.video_url) ?? null
  const chips = positionChips(slug, m)
  const who = speakerLine(m)
  const others = commentersLine(m, who ? 'Also spoke on it' : 'Spoke on it at this meeting')
  return (
    <li className={`topic-story-item topic-story-card${primary ? ' is-linked' : ''}`} data-testid="said-card">
      {primary ? (
        <AnyLink href={primary} className="topic-story-item-title topic-story-card-link" label={`${linkText} (opens the meeting)`}>
          {linkText}
        </AnyLink>
      ) : (
        <p className="topic-story-item-title">{linkText}</p>
      )}
      <p className="topic-story-item-meta">{[m.jurisdiction_name ?? m.city, m.state].filter(Boolean).join(', ')}</p>
      {/* Open Publica's terms ask every use of a meeting to cite it with a link (#2725): the playing link above is the
          recording, this one is the transcript's source. */}
      {m.video_id.startsWith('openpublica:') && m.video_url && (
        <p className="topic-story-item-meta">
          <AnyLink href={m.video_url} label={`Transcript from Open Publica: ${linkText}`}>Transcript: Open Publica</AnyLink>
        </p>
      )}
      {hasQuoteText(m.excerpt) && <blockquote className="topic-story-quote">“{highlightSnippet(m.excerpt)}”</blockquote>}
      <p className={`topic-story-speaker${who ? '' : ' is-unknown'}`} data-testid="said-speaker">
        {who ? `Said by ${who}` : 'Speaker not identified'}
      </p>
      {others && <p className="topic-story-item-meta">{others}</p>}
      {chips.length > 0 && (
        <ul className="topic-story-chips" aria-label="Positions on record">
          {chips.map((c) => (
            <li key={c.source} className={`topic-story-chip is-${c.side}`} data-source={c.source}>
              {c.label}
            </li>
          ))}
        </ul>
      )}
      <p className="topic-story-card-links">
        {watch && (
          <a href={watch} target="_blank" rel="noopener noreferrer">
            Watch the meeting ↗
          </a>
        )}
      </p>
    </li>
  )
}

/**
 * One decision card (#1293): its title links the decision's page, or our page for its meeting when it has none (#6071: an
 * item with no debate, or a vote Open Publica records). The whole card opens the same page on a phone.
 */
export function TopicDecisionCard({ d }: { d: TopicDecision }) {
  const date = fmtDate(d.meeting_date)
  const meetingText = [d.meeting_name ?? 'Meeting', date].filter(Boolean).join(' · ')
  const meetingHref = (d.meeting_url ? meetingPageHref({ url: d.meeting_url }) : internalMeetingUrl(d.video_url)) ?? null
  const primary = d.decision_url ?? meetingHref
  return (
    <li className={`topic-story-item topic-story-card${primary ? ' is-linked' : ''}`} data-testid="decision-card" data-relevance={d.relevance}>
      {primary ? (
        <Link to={primary} className="topic-story-item-title topic-story-card-link">
          {d.title}
        </Link>
      ) : (
        <p className="topic-story-item-title">{d.title}</p>
      )}
      <p className="topic-story-item-meta">
        {[d.jurisdiction_name, d.state_code].filter(Boolean).join(', ')}
        {d.outcome ? ` · ${d.outcome}` : ''}
      </p>
      {d.excerpt && <p className="topic-story-item-body">{highlightSnippet(d.excerpt)}</p>}
      {decisionPeopleLines(d).length > 0 && (
        <ul className="topic-story-people" aria-label="Who was on each side" data-testid="decision-people">
          {decisionPeopleLines(d).map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      <p className="topic-story-card-links">
        {meetingHref ? (
          <AnyLink href={meetingHref} label={`${meetingText} (opens the meeting)`}>
            {meetingText}
          </AnyLink>
        ) : (
          <span>{meetingText}</span>
        )}
        {d.decision_url && <Link to={d.decision_url}>Decision details</Link>}
        {/* Open Publica's terms ask every use of a meeting to cite it with a link (#2725). */}
        {d.source_url && (
          <AnyLink href={d.source_url} label={`Vote record from Open Publica: ${d.title}`}>
            Vote record: Open Publica
          </AnyLink>
        )}
      </p>
    </li>
  )
}

/**
 * One Decisions panel ("Decisions on <topic>" or "Mentioned in passing", #1293) in the form the shared display rule picks
 * from its whole-scope count (utils/displayFit `pickDisplay`, #1289): nothing for 0, the cards for a handful, and otherwise
 * a sentence with the listed cards under a fold. The cards keep their matched passage (CLAUDE.md, match evidence), so a
 * unit chart, which would drop it, is not drawn here; its count sentence stands in.
 */
export function DecisionPanel({
  heading,
  total,
  items,
  testId,
  lead,
  open = false,
  footer,
}: {
  heading: string
  total: number
  items: TopicDecision[]
  testId: string
  /** The count sentence for the folded form ("6 decisions only mention it in passing."). */
  lead: string
  /** Show the newest cards outright, whatever the total: the list the screen is for (#6071). */
  open?: boolean
  /** The list's last row ("Show more"): a phone's fold (useScreenFit) never splits a list, so the two wait together. */
  footer?: ReactNode
}) {
  const display = pickDisplay({ items: total })
  if (display.kind === 'empty' || items.length === 0) return null
  const cards = (
    <ul className="topic-story-list" data-testid={testId}>
      {items.map((x) => (
        <TopicDecisionCard key={x.decision_id} d={x} />
      ))}
      {footer && <li>{footer}</li>}
    </ul>
  )
  return (
    <section className="topic-story-panel" data-display={display.kind}>
      <h3 className="topic-story-subhead">{heading}</h3>
      {open || display.kind === 'list' ? (
        cards
      ) : (
        <>
          <p className="stance-fit-lead">{lead}</p>
          <details className="stance-fit-more">
            <summary>
              Show the {items.length < total ? `newest ${items.length.toLocaleString('en-US')}` : items.length.toLocaleString('en-US')}
            </summary>
            {cards}
          </details>
        </>
      )}
    </section>
  )
}

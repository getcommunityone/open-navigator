import type { ReactNode } from 'react'
import { clockTime } from '../../lib/youtubeEmbed'
import type { VoteEvidence } from './compareLayers'

/**
 * #3195: the Official votes layer's hover card for a county: one vote as the read heard it, the outcome and tally first,
 * then the item it was on, the movers where a name was heard (officials in their role), and our meeting page at the second
 * the vote was taken. The item title is our reading's, not a quote, so it is never drawn in quote marks; the outcome is
 * what the body did, never a side.
 */
export default function VoteCard({ vote, place, children }: { vote: VoteEvidence; place: string; children?: ReactNode }) {
  const at = vote.start_seconds != null && vote.start_seconds > 0 ? clockTime(vote.start_seconds) : null
  return (
    <figure className="qcard qcard--card qcard--compact map-hover-card" data-vote-card="">
      <div className="qcard-in">
        <div className="qcard-text">
          {place ? (
            <p className="qcard-counts" data-place="">
              {place}
            </p>
          ) : null}
          <p className="qcard-lead" data-vote-outcome="">
            <span className="qcard-lead-name">Vote: {vote.outcome}</span>
          </p>
          <p className="qcard-where" data-vote-item="">
            On: {vote.item}
          </p>
          {vote.movers ? <p className="qcard-where qcard-attrib">{vote.movers}</p> : null}
          {vote.meeting_href ? (
            <p className="qcard-where" data-vote-link="">
              <a href={vote.meeting_href}>{at ? `Open the meeting at ${at} →` : 'Open the meeting →'}</a>
            </p>
          ) : null}
          {children}
        </div>
      </div>
    </figure>
  )
}

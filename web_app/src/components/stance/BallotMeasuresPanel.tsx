import { useState } from 'react'
import { useTopicBallotMeasures } from '../../hooks/useTopicBallotMeasures'
import { ballotLabel, ballotResultText } from '../../utils/ballotMeasures'
import './BallotMeasuresPanel.css'

interface Props {
  topic: string
  stateCode?: string | null
  /** The scope label, matching the page's filter ("National", "California"). */
  scopeLabel: string
  subject: string
}

const FIRST_ITEMS = 6
const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * Statewide ballot measures on a topic (#2105): what voters decided, and what is on the ballot next. Each measure names
 * the term that tied it to the topic (match evidence) and links its source. A separate signal from the meeting map:
 * never blended into its colours.
 */
export default function BallotMeasuresPanel({ topic, stateCode, scopeLabel, subject }: Props) {
  const q = useTopicBallotMeasures(topic, stateCode)
  const [showAll, setShowAll] = useState(false)
  const title = (
    <p className="sc-h">
      Statewide ballot measures on {subject} · {scopeLabel}
    </p>
  )
  if (q.isLoading) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">Loading ballot measures…</p>
      </div>
    )
  }
  if (q.isError || !q.data) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note">Ballot measures could not be loaded right now.</p>
      </div>
    )
  }
  const d = q.data
  if (!d.available || d.total === 0) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">No statewide ballot measure on {subject} in {stateCode ? (d.state ?? stateCode) : 'any state'} in our records.</p>
      </div>
    )
  }
  const items = showAll ? d.measures : d.measures.slice(0, FIRST_ITEMS)
  return (
    <div className="sc-block bm">
      {title}
      <ol className="bm-list" data-testid="ballot-measures">
        {items.map((m) => (
          <li key={m.ballot_measure_result_id} className="bm-item">
            <div className="bm-when">
              <span className="bm-year">{m.election_year ?? '—'}</span>
              <span className="bm-state">{m.state ?? m.state_code}</span>
            </div>
            <div className="bm-body">
              <p className="bm-result">
                <span className={`bm-tag bm-tag--${m.status}`}>{ballotResultText(m)}</span>
                {ballotLabel(m) && <span>{ballotLabel(m)}</span>}
                {m.measure_type && <span>{m.measure_type}</span>}
              </p>
              <p className="bm-title">{m.measure_title}</p>
              <p className="bm-meta">
                Listed because it mentions <mark>{m.matched_term}</mark>
              </p>
              <a className="bm-go" href={m.source_url} target="_blank" rel="noopener noreferrer">
                {m.source_name} →
              </a>
            </div>
          </li>
        ))}
      </ol>
      {d.measures.length > FIRST_ITEMS && (
        <button type="button" className="lm-chip" onClick={() => setShowAll((v) => !v)}>
          {showAll ? 'Show fewer' : `Show all ${fmt(d.measures.length)}`}
        </button>
      )}
      {d.total > d.measures.length && <p className="sc-note">Showing the latest {fmt(d.measures.length)} of {fmt(d.total)}.</p>}
      <p className="sc-note">
        How voters decided, from the {d.source_name}. This is not what was said at meetings: the meeting map keeps its own
        colours.{d.counts.result_not_loaded > 0 ? ` ${fmt(d.counts.result_not_loaded)} older ${d.counts.result_not_loaded === 1 ? 'measure has' : 'measures have'} no result in our copy.` : ''}
      </p>
    </div>
  )
}

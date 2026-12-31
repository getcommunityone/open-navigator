// A meeting's decisions, each with its topic, its result and its vote, opening its own page (#5569). The meeting's page
// lists them all; a decision's page lists the others made at the same meeting.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { voteLabel, voteWords } from './recordText'
import { OutcomePill } from './RecordResult'

export interface ListedDecision {
  event_decision_id: string
  headline?: string | null
  outcome?: string | null
  primary_theme?: string | null
  vote_yes?: number | null
  vote_no?: number | null
}

export const FIRST_SHOWN = 6

export default function MeetingDecisions({ decisions, first = FIRST_SHOWN }: { decisions: readonly ListedDecision[]; first?: number }) {
  const [all, setAll] = useState(false)
  const shown = all ? decisions : decisions.slice(0, first)
  return (
    <>
      <ul className="m-0 list-none divide-y divide-stone-200 p-0" data-testid="meeting-decisions">
        {shown.map((d) => {
          const outcome = d.outcome?.trim() || null
          const vote = voteWords(outcome, d.vote_yes, d.vote_no)
          return (
            <li key={d.event_decision_id} className="relative py-3 hover:bg-stone-50">
              {d.primary_theme && <p className="m-0 text-sm text-stone-600">{d.primary_theme}</p>}
              <h3 className="m-0 mt-0.5 text-base font-semibold leading-snug text-stone-900">
                {/* The whole row opens the decision. */}
                <Link to={`/decisions/${encodeURIComponent(d.event_decision_id)}`} className="after:absolute after:inset-0 after:content-[''] hover:text-teal-800 hover:underline">
                  {d.headline || 'Decision'}
                </Link>
              </h3>
              <p className="m-0 mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-700">
                {outcome ? <OutcomePill outcome={outcome} /> : <span>Outcome: not recorded</span>}
                {vote && <span>{vote}</span>}
              </p>
            </li>
          )
        })}
      </ul>
      {!all && decisions.length > first && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="mt-2 inline-flex min-h-[44px] items-center rounded-full border border-[#0f766e] bg-white px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50"
        >
          Show all {decisions.length}
        </button>
      )}
    </>
  )
}

/** Something else the meeting decided, with little or no debate (#5821). It has no page of its own to open. */
export interface OtherAction {
  action_id: string
  title: string
  outcome: string
  /** "Unanimous" or "Voice vote", when the record gives words and no count. */
  vote_text?: string | null
  vote_yes?: number | null
  vote_no?: number | null
  source: 'recording' | 'openpublica'
}

export function OtherActions({ actions, first = FIRST_SHOWN }: { actions: readonly OtherAction[]; first?: number }) {
  const [all, setAll] = useState(false)
  const shown = all ? actions : actions.slice(0, first)
  return (
    <>
      <ul className="m-0 list-none divide-y divide-stone-200 p-0" data-testid="other-actions">
        {shown.map((a) => {
          const vote = voteLabel(a.vote_yes, a.vote_no) ?? a.vote_text
          return (
            <li key={a.action_id} className="py-3">
              <p className="m-0 text-base leading-snug text-stone-900">{a.title}</p>
              <p className="m-0 mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-700">
                <OutcomePill outcome={a.outcome} />
                {vote && <span>{vote}</span>}
              </p>
            </li>
          )
        })}
      </ul>
      {!all && actions.length > first && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="mt-2 inline-flex min-h-[44px] items-center rounded-full border border-[#0f766e] bg-white px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50"
        >
          Show all {actions.length}
        </button>
      )}
    </>
  )
}

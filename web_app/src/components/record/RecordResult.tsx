// How a decision came out, in the record's own word, with its vote; and a meeting's decisions by result (#5569).
import { outcomeTone } from '../../utils/decisionOutcome'
import { TONE_CLASS, resultCounts, voteWords } from './recordText'

/** The result pill the lists and the top share. The word says it; the colour only repeats it. */
export function OutcomePill({ outcome, className = '' }: { outcome: string; className?: string }) {
  return (
    <span className={`inline-block rounded-2xl px-2.5 py-0.5 text-sm font-bold ${TONE_CLASS[outcomeTone(outcome)]} ${className}`}>
      <span className="sr-only">Outcome: </span>
      {outcome}
    </span>
  )
}

export function DecisionResult({ outcome, yes, no }: { outcome?: string | null; yes?: number | null; no?: number | null }) {
  const word = outcome?.trim() || null
  const vote = voteWords(word, yes, no)
  return (
    <p className="m-0 flex flex-wrap items-center gap-x-3 gap-y-1 text-base font-semibold" data-testid="outcome-chip">
      {word ? <OutcomePill outcome={word} /> : <span>Outcome: not recorded</span>}
      {vote && <span data-testid="record-vote">{vote}</span>}
    </p>
  )
}

const SQUARE = { approved: 'bg-[#4ade80]', denied: 'bg-[#f87171]', held: 'bg-[#fbbf24]', neutral: 'bg-[#d6d3d1]' } as const

/** A long meeting's squares fill the screen and count nothing a reader can count; its words still do (#5821). */
const MOST_SQUARES = 24

/** "6 decisions: 4 approved, 1 denied, 1 on hold", with a square for each. One decision shows its own result and vote. */
export function MeetingResult({ decisions }: { decisions: readonly { outcome?: string | null; vote_yes?: number | null; vote_no?: number | null }[] }) {
  if (decisions.length === 0) return <p className="m-0 text-base font-semibold" data-testid="record-tally">No decisions on record from this meeting</p>
  if (decisions.length === 1) return <DecisionResult outcome={decisions[0].outcome} yes={decisions[0].vote_yes} no={decisions[0].vote_no} />
  const counts = resultCounts(decisions)
  return (
    <p className="m-0 flex flex-wrap items-center gap-x-3 gap-y-1 text-base font-semibold" data-testid="record-tally">
      {decisions.length <= MOST_SQUARES && (
        <span aria-hidden="true" className="flex flex-wrap gap-1">
          {counts.flatMap((c) => Array.from({ length: c.count }, (_, i) => <span key={`${c.tone}${i}`} className={`h-3.5 w-3.5 rounded-sm ${SQUARE[c.tone]}`} />))}
        </span>
      )}
      <span>
        {decisions.length} decisions: {counts.map((c) => `${c.count} ${c.word}`).join(', ')}
      </span>
    </p>
  )
}

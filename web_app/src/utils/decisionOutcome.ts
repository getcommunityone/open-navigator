// How a decision's recorded outcome is grouped and coloured on a town's page (#5093).

export type OutcomeTone = 'approved' | 'denied' | 'held' | 'neutral'

/** The colours of the chip a list row says the result on, by group. */
export const OUTCOME_CHIP: Record<OutcomeTone, string> = {
  approved: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  denied: 'border-rose-200 bg-rose-50 text-rose-900',
  held: 'border-amber-200 bg-amber-50 text-amber-900',
  neutral: 'border-slate-200 bg-slate-50 text-slate-700',
}

/** "Discussion held", "Public hearing held": it took place. Nothing was put off. */
const TOOK_PLACE = /\b(discussion|hearing|reading|session|meeting|workshop) held\b/g
const NEGATED = /\bnot (approved|passed|adopted|granted|carried|confirmed)\b/g
const DENIED = /\b(denied|failed|rejected|defeated|vetoed)\b/
/** "Carried over" and "passed over" put an item off; they are tested before "carried" and "passed" can count. */
const PUT_OFF = /\b((carried|passed|held|laid) over|layover|held|hold|deferred|tabled|postponed|continued)\b/
const PUT_OFF_PHRASE = /\b(carried|passed|held|laid) over\b/g
const APPROVED = /\b(approved|passed|adopted|granted|carried|confirmed)\b/
/** The record names more than one result: parts of an item, or clauses of one line. */
const SEVERAL = /\bpartial(ly)?\b|\bin part\b|[;,/]/

/**
 * The record's outcome in one of four groups. "Not approved" is never an approval, and an outcome that is part approval
 * and part something else is in none of the three: its own words say it better.
 */
export function outcomeTone(outcome: string | null | undefined): OutcomeTone {
  const s = (outcome ?? '').trim().toLowerCase().replace(TOOK_PLACE, '')
  const negated = s.search(NEGATED) >= 0
  const rest = s.replace(NEGATED, '')
  const denied = negated || DENIED.test(rest)
  const held = PUT_OFF.test(rest)
  const approved = APPROVED.test(rest.replace(PUT_OFF_PHRASE, ''))
  if (approved && (denied || held) && SEVERAL.test(rest)) return 'neutral'
  if (denied) return 'denied'
  if (held) return 'held'
  return approved ? 'approved' : 'neutral'
}

/** The words on the outcome chip: the record's own, except that every way of putting an item off reads "On hold". */
export function outcomeLabel(outcome: string | null | undefined): string | null {
  return outcomeTone(outcome) === 'held' ? 'On hold' : outcome?.trim() || null
}

const PROCEDURAL_RE =
  /^(?:(?:adopt|approve|accept)\s+|(?:adoption|approval|acceptance)\s+of\s+)(?:(?:the|committee|council|board|commission|regular|previous|prior|meeting)\s+)*(?:agenda|minutes)\b|^(?:call to order|adjourn|adjournment|roll call|invocation|pledge of allegiance)\b/i

/** A vote that only runs the meeting (its agenda, minutes, adjournment): not a decision a reader came for. */
export function isProcedural(headline: string | null | undefined): boolean {
  return PROCEDURAL_RE.test((headline ?? '').trim())
}

// How a decision's recorded outcome is grouped and coloured on a town's page (#5093).

export type OutcomeTone = 'approved' | 'denied' | 'held' | 'neutral'

/** The record's outcome in one of four groups. "Not approved" and "Approval denied" are never approvals. */
export function outcomeTone(outcome: string | null | undefined): OutcomeTone {
  const s = (outcome ?? '').trim().toLowerCase()
  if (/\b(denied|failed|rejected|defeated|vetoed)\b|\bnot (approved|passed|adopted|granted|carried|confirmed)\b/.test(s)) return 'denied'
  if (/\b(held|on hold|hold|deferred|tabled|postponed|continued|laid over)\b/.test(s)) return 'held'
  if (/\b(approved|passed|adopted|granted|carried|confirmed)\b/.test(s)) return 'approved'
  return 'neutral'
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

// What the decision page calls each view in "Where they disagreed" (#4421). "The prevailing view" is a fact only when
// something was decided by a recorded vote and the view argued for what happened. The AI's `dominant_view` is the view
// that led the discussion, not the vote: in a sample of 14 denials one led for "approve the variance" and lost 4-5. Every
// other case uses words that rank nothing ("One view", "Another view"). "The other side" is never used: it casts views as
// teams (release review B9, AGENTS.md "Nonprofit and neutral").

const DEFERRED = /\b(defer|tabl|postpon|continu|held|hold|withdr)/i
const PASSED = /\b(approv|adopt|pass|grant|authori[sz]|award|ratif|accept|enact|recommended for approval)/i
const FAILED = /\b(deni|deny|fail|reject|defeat|disapprov)/i
const ARGUES_YES = /^\s*(?:to\s+)?(?:approve|approval|grant|allow|adopt|pass|authori[sz]e|support|accept|award|move forward|proceed)\b/i
const ARGUES_NO = /^\s*(?:to\s+)?(?:deny|denial|reject|oppose|vote (?:no|against)|withdraw|rescind|halt|stop|block)\b/i

/** True when the outcome is a decision (passed or failed), not a delay, a discussion or a report. */
export function isDecidedOutcome(outcome: string | null | undefined): boolean {
  const o = outcome ?? ''
  return !DEFERRED.test(o) && (PASSED.test(o) || FAILED.test(o))
}

/**
 * True when the leading view may be called "the prevailing view": a decided outcome, a recorded vote, and a proposed
 * remedy that doesn't argue the opposite of what happened.
 */
export function viewPrevailed(
  outcome: string | null | undefined,
  yes: number,
  no: number,
  remedy: unknown,
): boolean {
  if (!isDecidedOutcome(outcome) || yes + no <= 0) return false
  const r = typeof remedy === 'string' ? remedy : ''
  const failed = FAILED.test(outcome ?? '') && !PASSED.test(outcome ?? '')
  return failed ? !ARGUES_YES.test(r) : !ARGUES_NO.test(r)
}

/** The small label over one view card. */
export function viewKicker(o: {
  first: boolean
  solo: boolean
  prevailed: boolean
  unanimous?: boolean
  deferred?: boolean
}): string {
  if (o.deferred && o.first) return 'Why it was deferred'
  if (o.solo) return o.unanimous ? 'Unanimous' : o.prevailed ? 'The prevailing view' : 'The view raised'
  if (o.first) return o.prevailed ? 'The prevailing view' : 'One view'
  return o.prevailed ? 'Other view raised' : 'Another view'
}

/** The line over the whole block. */
export function viewsEyebrow(o: { single: boolean; prevailed: boolean; unanimous?: boolean }): string {
  if (!o.single) return 'Where they disagreed'
  return o.unanimous ? 'Unanimous' : o.prevailed ? 'The prevailing view' : 'The view raised'
}

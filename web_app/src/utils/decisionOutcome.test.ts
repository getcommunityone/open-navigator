import { describe, expect, it } from 'vitest'
import { outcomeTone, type OutcomeTone } from './decisionOutcome'

// Wordings recorded on the local warehouse's decisions, the ones the old rule read wrong (#5280).
const CASES: [string, OutcomeTone][] = [
  ['Carried Over', 'held'],
  ['Passed Over (Recommendation)', 'held'],
  ['Layover', 'held'],
  ['Held Over', 'held'],
  ['Held in Committee', 'held'],
  ['Discussion Held, No Formal Action Taken', 'neutral'],
  ['Second Reading and Public Hearing Held', 'neutral'],
  ['Public Hearing Held, Approved', 'approved'],
  ['Approved in part, Denied in part', 'neutral'],
  ['Partially Approved / Partially Denied', 'neutral'],
  ['Approved (fence only, with stipulations); Gates continued', 'neutral'],
  ['Resolution 14 Approved; Resolution 15 Carried Over', 'neutral'],
  ['Not approved', 'denied'],
  ['Failed to restore partial funding', 'denied'],
  ['Approved with conditions', 'approved'],
  ['Carried', 'approved'],
  ['Tabled', 'held'],
  ['Denied', 'denied'],
]

describe('outcomeTone', () => {
  it.each(CASES)('reads "%s" as %s', (outcome, tone) => {
    expect(outcomeTone(outcome)).toBe(tone)
  })
})

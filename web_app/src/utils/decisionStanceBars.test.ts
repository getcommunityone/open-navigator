import { describe, expect, it } from 'vitest'
import { NO_PUBLIC_COMMENT, STANCE_BAR_LEGEND, sortByNetSupport, stanceBarRow, stanceBars, type DecisionStanceItem } from './decisionStanceBars'

// Test-only rows: nothing here is served by the app.
const d = (id: string, f: number, a: number, q = 0, n = 0): DecisionStanceItem => ({
  event_decision_id: id,
  headline: `Decision ${id}`,
  jurisdiction_name: 'Testville',
  state_code: 'ZZ',
  speakers_for: f,
  speakers_against: a,
  speakers_question: q,
  speakers_neutral: n,
  speakers_total: f + a + q + n,
  net_support: f - a,
})

describe('decision stance bars (#854)', () => {
  it('stacks against left and for right, with question and no side next to the centre', () => {
    const row = stanceBarRow(d('1', 5, 2, 1, 3))!
    expect(row.segments.map((s) => [s.key, s.side, s.value])).toEqual([
      ['question', 'left', 1],
      ['against', 'left', 2],
      ['neutral', 'right', 3],
      ['for', 'right', 5],
    ])
    expect(row.endLeft).toBe('3')
    expect(row.endRight).toBe('8')
    expect(row.ariaLabel).toContain('11 public speakers, 2 against, 5 for, 1 asked a question, 3 no side')
  })

  it('drops empty segments and leaves out the end label of an empty side', () => {
    const row = stanceBarRow(d('2', 4, 0))!
    expect(row.segments.map((s) => s.key)).toEqual(['for'])
    expect(row.endLeft).toBeUndefined()
  })

  it('a decision with no speakers gets no bar, and the empty-state text says so', () => {
    expect(stanceBarRow(d('3', 0, 0))).toBeNull()
    expect(NO_PUBLIC_COMMENT).toBe('No public comment recorded')
  })

  it('sorts by net support, then by more speakers', () => {
    const sorted = sortByNetSupport([d('a', 1, 3), d('b', 5, 1), d('c', 2, 0, 4), d('d', 2, 0)])
    expect(sorted.map((x) => x.event_decision_id)).toEqual(['b', 'c', 'd', 'a'])
  })

  it('scales on the largest side total across the list', () => {
    const { rows, maxSide } = stanceBars([d('a', 1, 6, 1), d('b', 3, 0, 0, 2), d('z', 0, 0)])
    expect(rows).toHaveLength(2)
    expect(maxSide).toBe(7)
  })

  it('question and no side have their own colours', () => {
    expect(new Set(STANCE_BAR_LEGEND.map((l) => l.color)).size).toBe(STANCE_BAR_LEGEND.length)
  })

  it('the legend names every colour the bars draw', () => {
    const drawn = new Set(stanceBarRow(d('1', 1, 1, 1, 1))!.segments.map((s) => s.color))
    for (const c of drawn) expect(STANCE_BAR_LEGEND.some((l) => l.color === c)).toBe(true)
  })
})

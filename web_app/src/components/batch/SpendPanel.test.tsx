import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { SpendView } from './SpendPanel'
import { failedNote, formatUsd, lastDaysRows, paidWithLabel, splitParts, unpricedNote } from './spendLogic'

const split = { credit_usd: 0, paid_usd: 0, unrecorded_usd: 0 }
const zero = { cost_usd: null, call_count: 0, unpriced_call_count: 0, failed_call_count: 0, split }
const now = new Date(Date.UTC(2026, 11, 6, 12))

describe('formatUsd', () => {
  it('uses an em dash for unknown, never $0', () => {
    expect(formatUsd(null)).toBe('—')
    expect(formatUsd(undefined)).toBe('—')
  })
  it('uses 2 decimals, and 4 below one cent', () => {
    expect(formatUsd(12.3456)).toBe('$12.35')
    expect(formatUsd(0.00432)).toBe('$0.0043')
    expect(formatUsd(0.01)).toBe('$0.01')
  })
})

describe('unpricedNote', () => {
  it('is null for none and names the count otherwise', () => {
    expect(unpricedNote(0)).toBeNull()
    expect(unpricedNote(3)).toBe('3 calls have no price on file')
  })
})

describe('failedNote', () => {
  it('is null for none and says there was nothing to price otherwise', () => {
    expect(failedNote(0)).toBeNull()
    expect(failedNote(1)).toBe('1 call failed and returned nothing to price')
  })
})

describe('how it was paid', () => {
  it('says not recorded when nobody confirmed it', () => {
    expect(paidWithLabel(null)).toBe('Not recorded')
    expect(paidWithLabel('credit')).toBe('Credit')
    expect(paidWithLabel('free_tier')).toBe('Free tier')
  })
  it('lists only the parts of a total that have money in them', () => {
    expect(splitParts(zero)).toEqual([])
    expect(splitParts({ ...zero, split: { credit_usd: 1, paid_usd: 0, unrecorded_usd: 0.5 } })).toEqual([
      '$1.00 credit',
      '$0.50 not recorded',
    ])
  })
})

describe('lastDaysRows', () => {
  it('keeps the last 7 UTC days, today included', () => {
    const mk = (d: string) => ({ usage_date: d, stage: 's', model: 'm', api_mode: 'batch', paid_with: null, call_count: 1, cost_usd: 1, unpriced_call_count: 0, failed_call_count: 0 })
    const out = lastDaysRows([mk('2026-12-06'), mk('2026-11-30'), mk('2026-11-29')], 7, now)
    expect(out.map((r) => r.usage_date)).toEqual(['2026-12-06', '2026-11-30'])
  })
})

describe('SpendView', () => {
  const data = {
    as_of: '2026-12-05T12:00:00+00:00',
    totals: {
      today: zero,
      last_7d: { ...zero, cost_usd: 1.5, call_count: 12, unpriced_call_count: 2, split: { ...split, credit_usd: 1.5 } },
      last_30d: { cost_usd: 4.25, call_count: 45, unpriced_call_count: 2, failed_call_count: 3, split: { ...split, credit_usd: 1.5, unrecorded_usd: 2.75 } },
    },
    rows: [
      { usage_date: '2026-12-06', stage: 'analyze', model: 'gemini-x', api_mode: 'batch', paid_with: 'credit' as const, call_count: 10, cost_usd: 1.5, unpriced_call_count: 0, failed_call_count: 1 },
      { usage_date: '2026-12-06', stage: 'screen', model: 'mystery', api_mode: 'interactive', paid_with: null, call_count: 2, cost_usd: null, unpriced_call_count: 2, failed_call_count: 0 },
      { usage_date: '2026-12-06', stage: 'broken', model: 'gemini-y', api_mode: 'interactive', paid_with: null, call_count: 3, cost_usd: null, unpriced_call_count: 0, failed_call_count: 3 },
    ],
  }
  it('renders totals, unpriced dash and the note', () => {
    const html = renderToStaticMarkup(<SpendView data={data} now={now} />)
    expect(html).toContain('$1.50')
    expect(html).toContain('$4.25')
    expect(html).toContain('2 calls have no price on file')
    expect(html).toContain('mystery')
    expect(html).toContain('$2.75 not recorded')
    expect(html).toContain('>Credit<')
    expect(html).toContain('(1 failed)')
    expect(html).toContain('(all failed)')
    expect(html).toContain('3 calls failed and returned nothing to price')
    expect(html).not.toContain('$0.00')
    expect(html).toContain('—')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { BudgetResponse } from '../../api/batchJobs'
import { BudgetView } from './BudgetPanel'
import { budgetLineLabel, dailyBudgetSentence } from './spendLogic'

const line = (model: string, spent: number, limit: number | null, calls = 0, unpriced = 0) => ({
  model,
  call_count: calls,
  unpriced_call_count: unpriced,
  spent_usd: spent,
  limit_usd: limit,
})

const base: BudgetResponse = {
  month: '2026-12',
  day: '2026-12-15',
  daily_limit_usd: 0,
  daily_spent_usd: 0,
  paid_jobs_blocked: true,
  blocked_by: ['daily'],
  lines: [line('claude-haiku-5-5', 0, 45), line('jev-', 0, 20), line('gemini-2.5-flash-lite', 0, null)],
  total: line('total', 0, 200),
}

describe('budgetLineLabel', () => {
  it('names Jev and web search in plain words', () => {
    expect(budgetLineLabel('jev-')).toBe('Jev (all versions)')
    expect(budgetLineLabel('web_search')).toBe('Web search')
    expect(budgetLineLabel('claude-haiku-5-5')).toBe('claude-haiku-5-5')
  })
})

describe('dailyBudgetSentence', () => {
  it('says paid jobs refuse to start at the $0 default', () => {
    expect(dailyBudgetSentence(base)).toContain('paid jobs refuse to start')
  })
  it('says how much of the day is spent, and when it is reached', () => {
    const open = { ...base, daily_limit_usd: 5, daily_spent_usd: 1.25, paid_jobs_blocked: false, blocked_by: [] }
    expect(dailyBudgetSentence(open)).toBe('$1.25 of $5.00 spent today.')
    const reached = { ...open, daily_spent_usd: 5, paid_jobs_blocked: true, blocked_by: ['daily'] }
    expect(dailyBudgetSentence(reached)).toContain('the daily budget is reached')
  })
  it('says when the month is spent though the day has room', () => {
    const month = { ...base, daily_limit_usd: 5, paid_jobs_blocked: true, blocked_by: ['monthly', 'monthly jev-'] }
    expect(dailyBudgetSentence(month)).toContain('the monthly budget is reached')
    const oneModel = { ...base, daily_limit_usd: 5, paid_jobs_blocked: false, blocked_by: ['monthly jev-'] }
    expect(dailyBudgetSentence(oneModel)).toContain('Jev (all versions)')
  })
})

describe('BudgetView', () => {
  it('lists lines with a limit or calls, then the total; no limit is a dash, never $0', () => {
    const data = {
      ...base,
      lines: [...base.lines, line('deepseek-flash', 0.5, null, 3, 1)],
      total: line('total', 0.5, 200, 3, 1),
    }
    const html = renderToStaticMarkup(<BudgetView data={data} />)
    expect(html).toContain('claude-haiku-5-5')
    expect(html).toContain('Jev (all versions)')
    expect(html).toContain('deepseek-flash')
    expect(html).not.toContain('gemini-2.5-flash-lite') // no limit and no calls: nothing to show
    expect(html).toContain('$200.00')
    expect(html).toContain('—')
    expect(html).toContain('1 call has no price on file, so it is not in the spend below.')
    expect(html.indexOf('Total')).toBeGreaterThan(html.indexOf('deepseek-flash'))
  })
})

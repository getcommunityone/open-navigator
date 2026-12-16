import type { BudgetResponse, PaidWith, SpendRow, SpendTotal } from '../../api/batchJobs'

/** Money for display: 2 decimals, 4 below $0.01; null (unknown) is an em dash, never $0. */
export function formatUsd(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const digits = v !== 0 && Math.abs(v) < 0.01 ? 4 : 2
  return `$${v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`
}

/** Rows whose usage_date falls in the last `days` UTC days (today counts as day 1). */
export function lastDaysRows(rows: SpendRow[], days: number, now: Date = new Date()): SpendRow[] {
  const cutoff = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - days + 1))
  const cut = cutoff.toISOString().slice(0, 10)
  return rows.filter((r) => r.usage_date >= cut)
}

/** Note for calls with no price, or null when there are none. */
export function unpricedNote(n: number): string | null {
  if (!n) return null
  return `${n.toLocaleString('en-US')} ${n === 1 ? 'call has' : 'calls have'} no price on file`
}

/** Note for calls that failed, or null when there are none. No tokens came back, so there is nothing to price. */
export function failedNote(n: number): string | null {
  if (!n) return null
  return `${n.toLocaleString('en-US')} ${n === 1 ? 'call' : 'calls'} failed and returned nothing to price`
}

const PAID_WITH: Record<PaidWith, string> = { free_tier: 'Free tier', credit: 'Credit', paid: 'Paid' }

/** How a row was paid, in plain words (#4088). */
export function paidWithLabel(p: PaidWith | null): string {
  return p ? PAID_WITH[p] : 'Not recorded'
}

/** A total by how it was paid, only the parts that have money in them. */
export function splitParts(t: SpendTotal): string[] {
  const parts: [string, number][] = [
    ['credit', t.split.credit_usd],
    ['paid', t.split.paid_usd],
    ['not recorded', t.split.unrecorded_usd],
  ]
  return parts.filter(([, v]) => v > 0).map(([label, v]) => `${formatUsd(v)} ${label}`)
}

/** A budget line's name in plain words: "jev-" covers every Jev version. */
export function budgetLineLabel(model: string): string {
  if (model === 'jev-') return 'Jev (all versions)'
  if (model === 'web_search') return 'Web search'
  return model
}

/** The plain sentence above the table: whether paid jobs may run, and why not. */
export function dailyBudgetSentence(data: BudgetResponse): string {
  if (data.daily_limit_usd <= 0) {
    return 'Daily budget is $0, so paid jobs refuse to start. Set LLM_DAILY_BUDGET_USD to allow them.'
  }
  const used = `${formatUsd(data.daily_spent_usd)} of ${formatUsd(data.daily_limit_usd)} spent today`
  const blocked = data.blocked_by ?? []
  if (blocked.includes('daily')) return `${used}: the daily budget is reached, so paid jobs stop.`
  if (blocked.includes('monthly')) return `${used}, but the monthly budget is reached, so paid jobs stop.`
  const models = blocked.filter((b) => b.startsWith('monthly ')).map((b) => budgetLineLabel(b.slice(8)))
  if (models.length) return `${used}. Over its monthly limit, so its jobs stop: ${models.join(', ')}.`
  return `${used}.`
}

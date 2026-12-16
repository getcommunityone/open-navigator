import { useQuery } from '@tanstack/react-query'
import { fetchLlmBudget, type BudgetResponse } from '../../api/batchJobs'
import { budgetLineLabel, dailyBudgetSentence, formatUsd, unpricedNote } from './spendLogic'

// #3031: the spending budget the batch jobs check before every paid model call, read from the usage logs.

export function BudgetView({ data }: { data: BudgetResponse }) {
  const unpriced = unpricedNote(data.total.unpriced_call_count)
  const rows = [...data.lines.filter((l) => l.call_count > 0 || l.limit_usd !== null), data.total]
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="Budget">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
        <span className="text-[10px] font-semibold text-slate-400">Budget</span>
        <span className="text-xs text-slate-500">{data.month} (UTC)</span>
      </div>
      <p className={`px-4 pt-3 text-sm ${data.paid_jobs_blocked ? 'text-amber-700' : 'text-slate-700'}`}>
        {dailyBudgetSentence(data)}
      </p>
      {unpriced ? <p className="px-4 pt-1 text-xs text-amber-700">{unpriced}, so it is not in the spend below.</p> : null}
      <div className="overflow-x-auto pt-2">
        <table className="min-w-full text-sm">
          <thead className="text-left text-xs text-slate-500">
            <tr>
              <th className="px-3 py-2">Model</th>
              <th className="px-3 py-2 text-right">Calls</th>
              <th className="px-3 py-2 text-right">Spent this month</th>
              <th className="px-3 py-2 text-right">Monthly limit</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((l) => (
              <tr key={l.model} className={l.model === 'total' ? 'font-semibold' : undefined}>
                <td className="px-3 py-1.5 text-slate-700">{l.model === 'total' ? 'Total' : budgetLineLabel(l.model)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{l.call_count.toLocaleString('en-US')}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{formatUsd(l.spent_usd)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{formatUsd(l.limit_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default function BudgetPanel() {
  const { data, isPending, isError } = useQuery({
    queryKey: ['batch-llm-budget'],
    queryFn: fetchLlmBudget,
    staleTime: 60_000,
    retry: 1,
  })
  if (isPending) return null
  if (isError || !data) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
        Budget is unavailable.
      </section>
    )
  }
  return <BudgetView data={data} />
}

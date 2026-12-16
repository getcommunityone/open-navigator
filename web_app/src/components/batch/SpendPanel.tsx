import { useQuery } from '@tanstack/react-query'
import { fetchSpend, type SpendResponse, type SpendTotal } from '../../api/batchJobs'
import { failedNote, formatUsd, lastDaysRows, paidWithLabel, splitParts, unpricedNote } from './spendLogic'

// #2073: model spend from gold.llm_cost_daily. Unknown cost renders as an em dash, never $0. How it was paid comes
// from the key's tier or the llm_payment_source seed; anything nobody confirmed says "Not recorded" (#4088).

export function SpendView({ data, now }: { data: SpendResponse; now?: Date }) {
  const rows = lastDaysRows(data.rows, 7, now)
  const month = data.totals.last_30d
  const note = unpricedNote(month.unpriced_call_count)
  const failed = failedNote(month.failed_call_count)
  const cards: [string, SpendTotal][] = [
    ['Today', data.totals.today],
    ['Last 7 days', data.totals.last_7d],
    ['Last 30 days', month],
  ]
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="Spend">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
        <span className="text-[10px] font-semibold text-slate-400">Spend</span>
        <span className="text-xs text-slate-500">
          Last loaded: {data.as_of ? new Date(data.as_of).toLocaleString() : '—'}
        </span>
      </div>
      <div className="grid grid-cols-3 gap-3 px-4 py-3">
        {cards.map(([label, total]) => (
          <div key={label} className="rounded-lg bg-slate-50 px-3 py-2">
            <div className="text-xs text-slate-500">{label}</div>
            <div className="text-lg font-semibold tabular-nums text-slate-900">{formatUsd(total.cost_usd)}</div>
            {splitParts(total).map((part) => (
              <div key={part} className="text-xs tabular-nums text-slate-600">{part}</div>
            ))}
          </div>
        ))}
      </div>
      {note ? <p className="px-4 pb-2 text-xs text-amber-700">{note} in the last 30 days.</p> : null}
      {failed ? <p className="px-4 pb-2 text-xs text-slate-500">{failed} in the last 30 days.</p> : null}
      {month.split.unrecorded_usd > 0 ? (
        <p className="px-4 pb-2 text-xs text-slate-500">
          Not recorded: nobody has confirmed whether a credit covered it.
        </p>
      ) : null}
      {rows.length === 0 ? (
        <p className="px-4 pb-3 text-sm text-slate-500">No usage recorded in the last 7 days.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="text-left text-xs text-slate-500">
              <tr>
                <th className="px-3 py-2">Date</th>
                <th className="px-3 py-2">Stage</th>
                <th className="px-3 py-2">Model</th>
                <th className="px-3 py-2 text-right">Calls</th>
                <th className="px-3 py-2 text-right">Cost</th>
                <th className="px-3 py-2">Paid with</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={`${r.usage_date}|${r.stage}|${r.model}|${r.api_mode}|${r.paid_with}`}>
                  <td className="px-3 py-1.5 text-slate-700">{r.usage_date}</td>
                  <td className="px-3 py-1.5 text-slate-700">{r.stage}</td>
                  <td className="px-3 py-1.5 text-slate-700">{r.model}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums">
                    {r.call_count.toLocaleString('en-US')}
                    {r.failed_call_count > 0 ? (
                      <span className="text-slate-500">
                        {r.failed_call_count === r.call_count
                          ? ' (all failed)'
                          : ` (${r.failed_call_count.toLocaleString('en-US')} failed)`}
                      </span>
                    ) : null}
                  </td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{formatUsd(r.cost_usd)}</td>
                  <td className="whitespace-nowrap px-3 py-1.5 text-slate-700">
                    {r.cost_usd === null ? '—' : paidWithLabel(r.paid_with)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default function SpendPanel() {
  const { data, isPending, isError } = useQuery({
    queryKey: ['batch-spend', 30],
    queryFn: () => fetchSpend(30),
    staleTime: 60_000,
    retry: 1,
  })
  if (isPending) return null
  if (isError || !data) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
        Spend is unavailable.
      </section>
    )
  }
  return <SpendView data={data} />
}

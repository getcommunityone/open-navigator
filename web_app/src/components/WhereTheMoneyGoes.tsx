// "Where the money goes" (#3470): a plain table of one government's spending by area, beside the Money game.
//
// Every row is a real /api/local-finance category (U.S. Census finance data): area, amount, share of direct
// spending, and the fiscal year and source named under the table. Nothing is filled in: a missing share shows "—",
// and with no categories the table says so instead of drawing empty rows (CLAUDE.md "No Fabricated Data").
// When the place asked for has no figures of its own, the API falls back to the state; the heading then names the
// state, and a line says the place's own figures aren't loaded (scope label matches the data, web_app/CLAUDE.md).
import { useQuery } from '@tanstack/react-query'
import { fetchLocalFinance, type LocalFinance } from '../api/localFinance'

const FONT = { fontFamily: "'DM Sans', system-ui, sans-serif" }

function usd(amount: number): string {
  // Pick the unit after rounding, so 999.96M reads "$1.0B", never "$1000.0M".
  if (amount >= 999.95e6) return `$${(amount / 1e9).toFixed(1)}B`
  if (amount >= 999.5e3) return `$${(amount / 1e6).toFixed(1)}M`
  if (amount >= 1e3) return `$${Math.round(amount / 1e3).toLocaleString('en-US')}K`
  return `$${amount.toLocaleString('en-US')}`
}

function pct(share: number | null): string {
  return share == null ? '—' : `${share.toFixed(share < 10 ? 1 : 0)}%`
}

/** The table for one finance answer. Exported for tests. */
export function WhereTheMoneyGoesTable({
  finance,
  requestedLabel,
  requestedLevel,
}: {
  finance: LocalFinance
  /** The place the reader picked, e.g. "Northport"; only when a city or county was asked for. */
  requestedLabel?: string
  /** The level asked for: the city when a city was given, else the county. */
  requestedLevel?: 'city' | 'county'
}) {
  const rows = [...finance.categories].sort((a, b) => b.amount - a.amount)
  // The API answered for another government than the one asked for: a state fallback, the county of a city with no
  // figures of its own, or (with no state row) the state's largest government.
  const fellBack = !!requestedLabel && (!finance.matched || (!!requestedLevel && finance.level !== requestedLevel))
  return (
    <div className="mx-auto mt-6 w-full max-w-[640px] rounded-2xl border border-[#e2eaea] bg-white p-5" style={FONT}>
      <h3 className="text-[17px] font-semibold text-[#0f2b2b]">
        Where {finance.jurisdiction_name}&apos;s money goes
      </h3>
      {fellBack && requestedLabel && (
        <p className="mt-1 text-[13px] text-[#4f6f6f]">
          We don&apos;t have {requestedLabel}&apos;s own figures yet, so these are{' '}
          {finance.level === 'state' ? 'statewide' : <>for {finance.jurisdiction_name}</>}.
        </p>
      )}
      {rows.length === 0 ? (
        <p className="mt-3 text-[14px] text-[#4f6f6f]">No spending breakdown is available for this government yet.</p>
      ) : (
        <table className="mt-3 w-full text-left text-[14px]">
          <caption className="sr-only">
            Spending by area, fiscal year {finance.fiscal_year}
          </caption>
          <thead>
            <tr className="border-b border-[#e2eaea] text-[12px] text-[#4f6f6f]">
              <th scope="col" className="py-1.5 font-medium">Area</th>
              <th scope="col" className="py-1.5 text-right font-medium">Amount</th>
              <th scope="col" className="py-1.5 text-right font-medium">Share</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.category} className="border-b border-[#f0f4f4] last:border-0">
                <th scope="row" className="py-1.5 font-normal text-[#0f2b2b]">{c.category}</th>
                <td className="py-1.5 text-right tabular-nums text-[#0f2b2b]">{usd(c.amount)}</td>
                <td className="py-1.5 text-right tabular-nums text-[#4f6f6f]">{pct(c.share_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="mt-3 text-[12px] leading-relaxed text-[#4f6f6f]">
        Fiscal year {finance.fiscal_year}
        {finance.direct_expenditure != null && <> · {usd(finance.direct_expenditure)} spent directly</>}. Source:{' '}
        {finance.source}.
      </p>
    </div>
  )
}

/** Loads the place's finance and shows the table; shows nothing while loading or when the API has no answer. */
export default function WhereTheMoneyGoes({
  stateCode,
  city,
  county,
  requestedLabel,
}: {
  stateCode: string
  city?: string
  county?: string
  requestedLabel?: string
}) {
  const requestedLevel = city ? 'city' : county ? 'county' : undefined
  const q = useQuery<LocalFinance>({
    queryKey: ['local-finance', stateCode, city ?? '', county ?? ''],
    queryFn: () => fetchLocalFinance({ state: stateCode, city, county }),
    enabled: !!stateCode,
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  if (!q.data) return null
  return (
    <WhereTheMoneyGoesTable
      finance={q.data}
      requestedLabel={requestedLevel ? requestedLabel : undefined}
      requestedLevel={requestedLevel}
    />
  )
}

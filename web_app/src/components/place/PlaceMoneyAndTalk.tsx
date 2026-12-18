// What a town spends on each subject beside how often its meetings decide on it (#4226), on the town's Government tab.
// Drawn only when the town has both on record (place_money_and_talk): never a guess, never another place's figure.
import { useQuery } from '@tanstack/react-query'
import { fetchPlaceMoneyAndTalk, type PlaceMoneyTalk, type PlaceMoneyTalkCategory } from '../../api/moneyTalk'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'

/** The two colours of the chart; the key reads from these too. */
export const MONEY_COLOR = '#0f766e'
export const TALK_COLOR = '#b45309'

const LEGEND: LegendItem[] = [
  { key: 'money', label: 'Share of spending', color: MONEY_COLOR },
  { key: 'talk', label: 'Share of decisions', color: TALK_COLOR },
]

/** The category's name for a sentence: "Public Safety" → "public safety". */
const plain = (category: string) => category.replace(/&/g, 'and').toLowerCase()

function monthLabel(ym: string | null): string | null {
  if (!ym) return null
  const d = new Date(`${ym}-01T00:00:00`)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
}

const top = (cats: PlaceMoneyTalkCategory[], by: (c: PlaceMoneyTalkCategory) => number | null) =>
  cats.reduce<PlaceMoneyTalkCategory | null>((best, c) => ((by(c) ?? 0) > (best ? (by(best) ?? 0) : 0) ? c : best), null)

/** The takeaway, from the figures: where the most money goes, and where the most decisions are. */
// eslint-disable-next-line react-refresh/only-export-components
export function moneyTalkTitle(data: PlaceMoneyTalk, placeName: string): string {
  const money = top(data.categories, (c) => c.budget_share_pct)
  const talk = top(data.categories, (c) => c.decision_count)
  if (!money) return `What ${placeName} spends, beside what its meetings decide`
  if (!talk || talk.category === money.category) {
    return talk
      ? `${placeName} spends the most on ${plain(money.category)}, and its meetings decide on it most too`
      : `${placeName} spends the most on ${plain(money.category)}`
  }
  return `${placeName} spends the most on ${plain(money.category)}, but its meetings decide most often on ${plain(talk.category)}`
}

function Bar({ pct, color, label }: { pct: number | null; color: string; label: string }) {
  const v = pct ?? 0
  return (
    <div className="flex items-center gap-2">
      <span className="sr-only">{label}</span>
      <div className="h-3 flex-1 overflow-hidden rounded bg-gray-100" aria-hidden="true">
        <div className="h-full rounded" style={{ width: `${Math.min(100, v)}%`, backgroundColor: color }} />
      </div>
      <span className="w-12 shrink-0 text-right text-sm tabular-nums text-gray-800">{pct === null ? '—' : `${Math.round(v)}%`}</span>
    </div>
  )
}

export function MoneyAndTalkChart({ data, placeName }: { data: PlaceMoneyTalk; placeName: string }) {
  if (!data.available || data.categories.length === 0) return null
  const from = monthLabel(data.first_month)
  const to = monthLabel(data.last_month)
  const span = from && to ? (from === to ? ` in ${from}` : ` from ${from} to ${to}`) : ' since 2020'
  return (
    <section className="mt-10" aria-labelledby="money-and-talk" data-testid="money-and-talk">
      <h2 id="money-and-talk" className="text-2xl font-bold text-gray-900">
        Money and talk
      </h2>
      <ChartFrame
        className="mt-3 rounded-lg border border-gray-200 bg-white p-4"
        titleAs="h3"
        title={moneyTalkTitle(data, placeName)}
        legend={LEGEND}
        legendFirst
        caption={`Each subject's share of ${placeName}'s spending in fiscal year ${data.fiscal_year}, beside its share of the ${data.total_decisions.toLocaleString()} decisions its meetings made${span}. Subjects with no budget line of their own, such as zoning, make up the rest of the decisions.`}
        titleSupport={`Spending: each category's percent of ${placeName}'s direct spending in fiscal year ${data.fiscal_year}, from the U.S. Census Bureau's Annual Survey of State and Local Government Finances. Decisions: the decisions we read from ${placeName}'s recorded meetings${span}, grouped by subject; each subject's percent of all of them. Shown only for a government with its own budget and at least 20 decisions.`}
        source={data.source}
      >
        <ul className="mt-2 space-y-4">
          {data.categories.map((c) => (
            <li key={c.category}>
              <p className="text-sm font-semibold text-gray-900">{c.category}</p>
              <Bar pct={c.budget_share_pct} color={MONEY_COLOR} label="Share of spending" />
              <Bar pct={c.decision_share_pct} color={TALK_COLOR} label="Share of decisions" />
            </li>
          ))}
        </ul>
      </ChartFrame>
    </section>
  )
}

export default function PlaceMoneyAndTalk({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const { data } = useQuery({
    queryKey: ['town', 'money-and-talk', jurisdictionId],
    queryFn: () => fetchPlaceMoneyAndTalk(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  return data ? <MoneyAndTalkChart data={data} placeName={placeName} /> : null
}

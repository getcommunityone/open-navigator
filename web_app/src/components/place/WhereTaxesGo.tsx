// "Where your taxes go" on a town's front page (#5595): the five largest shares of what this government spent, from the figures
// GET /api/local-finance serves. A government with none of its own on file has the way to the taxes tab and no figure, never the
// county's or the state's.
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchLocalFinance, type LocalFinance } from '../../api/localFinance'
import type { PlaceIdentity } from '../../api/places'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { townPath } from '../../utils/townPaths'
import ChartFrame from '../chart/ChartFrame'
import PanelSkeleton from '../loading/PanelSkeleton'
import PhoneFold from '../PhoneFold'
import { MONEY_COLOR } from './PlaceMoneyAndTalk'

const SHOWN = 5
/** An older year says little about what a town spends now. The same first year as Money and talk (place_money_and_talk). */
const FIRST_YEAR = 2020
/** Two shares this close, in points, have no clear largest. */
const TIE = 1

/** The largest shares, or none when the figures aren't this government's own, are old, or can't be shares of one whole. */
// eslint-disable-next-line react-refresh/only-export-components
export function largestShares(finance: LocalFinance | null | undefined) {
  if (!finance?.matched || !(Number(finance.fiscal_year) >= FIRST_YEAR)) return []
  // A correction can make an area negative, and then another passes 100%.
  if (finance.categories.some((c) => c.share_pct !== null && (c.share_pct < 0 || c.share_pct > 100))) return []
  return finance.categories.flatMap((c) => (c.share_pct !== null && c.share_pct > 0 ? [{ name: c.category, pct: c.share_pct }] : [])).slice(0, SHOWN)
}

/** What the chart says: the area with the largest share, in its year. The catch-all "Other & Debt" is not an area. */
// eslint-disable-next-line react-refresh/only-export-components
export function taxesTitle(shares: { name: string; pct: number }[], placeName: string, year: string): string {
  const [top, next] = shares
  if (!top || /^other\b/i.test(top.name) || (next && top.pct - next.pct < TIE)) return `What ${placeName} spends its money on`
  return `In fiscal year ${year}, ${placeName} spent the most on ${top.name.replace(/&/g, 'and').toLowerCase()}`
}

function Banner({ place }: { place: Pick<PlaceIdentity, 'jurisdiction_id'> }) {
  return (
    <div className="mt-3 flex flex-col gap-4 rounded-2xl border border-teal-300 bg-emerald-50 p-5 sm:flex-row sm:items-center" data-testid="taxes-banner">
      <div className="flex-1">
        <h3 className="m-0 text-lg font-bold text-gray-900">How much of your money is on the line?</h3>
        <p className="m-0 mt-1 text-gray-700">See what you pay, where it goes and what it means for your grandkids.</p>
      </div>
      <Link to={townPath(place.jurisdiction_id, 'money')} className="shrink-0 rounded-full bg-[#0f766e] px-6 py-3 text-center font-bold text-white hover:bg-[#115e59]">
        {PLAIN_NAMES.taxes} →
      </Link>
    </div>
  )
}

/** The drawing, apart from its request, so it is tested without one. */
export function WhereTaxesGoView({ place, finance, pending = false }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>; finance: LocalFinance | null | undefined; pending?: boolean }) {
  const shares = largestShares(finance)
  const chart = finance && shares.length > 0
  return (
    <PhoneFold title={PLAIN_NAMES.taxes} testId="town-taxes" link={chart ? { to: townPath(place.jurisdiction_id, 'money'), label: 'What you pay, and where it goes' } : undefined}>
      {pending ? (
        <PanelSkeleton what="what this government spends" minHeight={300} />
      ) : chart ? (
        <ChartFrame
          className="mt-3 rounded-xl border border-gray-200 bg-white p-4 sm:p-5"
          titleAs="h3"
          titleClassName="!text-lg !font-bold"
          title={taxesTitle(shares, place.name, String(finance.fiscal_year))}
          legend={[{ key: 'share', label: `Share of spending, fiscal year ${finance.fiscal_year}`, color: MONEY_COLOR }]}
          legendFirst
          titleSupport={`Each bar is one area's share of what ${place.name}'s own government spent directly in fiscal year ${finance.fiscal_year}, the newest year on file. The money comes from taxes and from other sources such as fees and grants. A school district with a budget of its own is not in it.`}
          caption={finance.categories.filter((c) => (c.share_pct ?? 0) > 0).length > shares.length ? 'The five largest areas. The rest are on the taxes page.' : undefined}
          source={finance.source}
        >
          <ul className="m-0 mt-3 list-none space-y-3 p-0">
            {shares.map((s) => (
              <li key={s.name} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 sm:grid-cols-[15rem_1fr_auto]" data-testid="taxes-share">
                <span className="text-[15px] font-semibold text-gray-900">{s.name}</span>
                <span className="text-right text-[15px] font-semibold tabular-nums text-gray-900 sm:order-last sm:w-14">{s.pct.toFixed(1)}%</span>
                {/* The whole track is 100%, so a bar's length is its share. */}
                <span className="col-span-2 h-3 overflow-hidden rounded bg-gray-100 sm:col-span-1" aria-hidden="true">
                  <span className="block h-full rounded" style={{ width: `${Math.min(100, s.pct)}%`, backgroundColor: MONEY_COLOR }} />
                </span>
              </li>
            ))}
          </ul>
        </ChartFrame>
      ) : (
        <Banner place={place} />
      )}
    </PhoneFold>
  )
}

export default function WhereTaxesGo({ place }: { place: PlaceIdentity }) {
  const state = place.state_code ?? ''
  const { data, isLoading } = useQuery({
    queryKey: ['local-finance', 'place', place.jurisdiction_id],
    queryFn: () => fetchLocalFinance({ state, jurisdictionId: place.jurisdiction_id }),
    enabled: state.length === 2,
    staleTime: 60 * 60_000,
    // A government with no figures on file is a 404: an answer, not a failure to try again.
    retry: false,
  })
  return <WhereTaxesGoView place={place} finance={data} pending={isLoading} />
}

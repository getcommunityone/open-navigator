import HowCalculated from '../stance/HowCalculated'
import type { Funder, Funders } from '../../api/fundingGrants'

const RULE =
  'Grants charities and private foundations reported to the IRS on Forms 990 and 990-PF. ' +
  'A grant counts when the recipient is registered as an employment nonprofit, or when its stated purpose names job training, ' +
  'placement, readiness, an apprenticeship or workforce development. ' +
  'Private foundations do not report a tax ID for the recipient, so their grants count only by purpose. ' +
  'Money moved between parts of the same organization is left out, as far as the names show it. ' +
  'The state is where the recipient is. ' +
  'How to apply is what a private foundation wrote on its newest Form 990-PF we hold, so check with the foundation first. ' +
  'Public charities do not report it.'

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
const plural = (n: number, one: string) => `${n.toLocaleString('en-US')} ${one}${n === 1 ? '' : 's'}`

/** Filings often give names in capitals; only those are re-cased. */
export function funderName(name: string | null | undefined): string {
  if (!name) return 'Name not given'
  if (name !== name.toUpperCase()) return name
  const small = new Set(['of', 'the', 'and', 'for', 'in'])
  return name.toLowerCase().split(' ').map((w, i) => (i > 0 && small.has(w) ? w : w.charAt(0).toUpperCase() + w.slice(1))).join(' ')
}

const MAX_WORDS = 160
/** The filing's own words, cut at a space; the filing itself is one click away. */
export function shortText(text: string): string {
  if (text.length <= MAX_WORDS) return text
  return `${text.slice(0, MAX_WORDS).replace(/\s+\S*$/, '')}…`
}

/** How to apply, from the foundation's Form 990-PF (#5230). Nothing when the filing doesn't say. */
function HowToApply({ funder: f }: { funder: Funder }) {
  if (f.accepts_unsolicited == null) return null
  return (
    <div className="mt-1 text-xs text-stone-600" data-how-to-apply="">
      {f.accepts_unsolicited ? 'Accepts requests' : 'Gives only to charities it chooses'}
      {f.accepts_unsolicited && f.deadline_text ? (f.deadline_text === 'No deadline' ? ' · No deadline' : ` · Deadline: “${shortText(f.deadline_text)}”`) : null}
      {f.accepts_unsolicited && f.restriction_text ? <span className="block">Restrictions: “{shortText(f.restriction_text)}”</span> : null}
      {f.application_source_url ? (
        <>
          {f.accepts_unsolicited && f.restriction_text ? null : ' · '}
          <a href={f.application_source_url} target="_blank" rel="noopener noreferrer" className="underline decoration-stone-300 hover:decoration-stone-700">
            From its {f.application_tax_year} filing
          </a>
        </>
      ) : null}
    </div>
  )
}

export interface WorkforceFundersListProps {
  stateName: string
  data?: Funders
  isLoading?: boolean
  isError?: boolean
}

/** "Who funds job and workforce nonprofits in [state]" on the Jobs and workforce story (#2838). */
export default function WorkforceFundersList({ stateName, data, isLoading, isError }: WorkforceFundersListProps) {
  const items = data?.items ?? []
  const years = data?.first_tax_year ? (data.first_tax_year === data.latest_tax_year ? data.first_tax_year : `${data.first_tax_year} to ${data.latest_tax_year}`) : null
  const method = `${RULE}${years ? ` Tax years ${years}. The newest years are only partly filed, so these totals will grow.` : ''}${data?.as_of ? ` Loaded ${data.as_of}.` : ''} Source: IRS filings.`
  return (
    <section aria-label={`Who funds job and workforce nonprofits in ${stateName}`} data-workforce-funders="" className="mt-4 rounded-lg border border-stone-200 bg-white p-4">
      <h2 className="font-display text-lg text-stone-900">
        Who funds job and workforce nonprofits in {stateName}
        <HowCalculated caption={{ method, basis: null }} />
      </h2>
      {isLoading ? (
        <p className="mt-2 text-sm text-stone-500" aria-busy="true">Loading funders…</p>
      ) : isError ? (
        <p className="mt-2 text-sm text-stone-500">The funders could not be loaded right now.</p>
      ) : !data || data.funder_count === 0 ? (
        <p className="mt-2 text-sm text-stone-500">No funders on record for {stateName}</p>
      ) : items.length === 0 ? (
        <p className="mt-2 text-sm text-stone-500">We found only {plural(data.grant_count, 'grant')} in {stateName}, too few to rank.</p>
      ) : (
        <>
          <p className="mt-1 text-sm text-stone-600">The largest of {plural(data.funder_count, 'funder')} in the filings we hold.</p>
          <ul className="mt-2 divide-y divide-stone-100">
            {items.map((f) => (
              <li key={f.grantor_ein} className="py-2">
                <span className="text-sm font-medium text-stone-900">{funderName(f.grantor_name)}</span>
                <div className="mt-0.5 text-xs text-stone-500">
                  {usd.format(f.total_amount)} in {plural(f.grant_count, 'grant')}
                  {' · '}
                  <a href={f.source_url} target="_blank" rel="noopener noreferrer" className="underline decoration-stone-300 hover:decoration-stone-700">
                    View an IRS filing ({f.latest_tax_year})
                  </a>
                </div>
                <HowToApply funder={f} />
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

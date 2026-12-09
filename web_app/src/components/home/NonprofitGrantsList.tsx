import HowCalculated from '../stance/HowCalculated'
import type { FundingGrant, FundingGrants } from '../../api/fundingGrants'

/** The short label that says why a grant is listed (the match evidence, from the API's `match_reason`). */
export const MATCH_LABEL: Record<FundingGrant['match_reason'], string> = {
  category: 'Education, employment or business grant',
  agency: 'Department of Labor',
  aln: 'Labor assistance listing (17.x)',
  keyword: 'Title is about workforce',
}

const RULE =
  'Open Grants.gov opportunities that nonprofits can apply for (eligibility: 501(c)(3) or other nonprofits, or unrestricted) ' +
  'and that are in the education/employment-training or business categories, come from the Department of Labor (agency or ' +
  'assistance listing 17.x), or have a workforce phrase in the title. Soonest deadline first, up to 50.'

/** Grants.gov titles can carry HTML entities (&rsquo;): show them as text, never as markup. */
export function plainTitle(t: string | null | undefined): string {
  if (!t) return 'Untitled opportunity'
  const named: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", rsquo: '’', lsquo: '‘', ndash: '–', mdash: '—', ldquo: '“', rdquo: '”', nbsp: ' ' }
  return t.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (m, e: string) => {
    if (e[0] === '#') {
      const n = e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10)
      return Number.isFinite(n) ? String.fromCodePoint(n) : m
    }
    return named[e.toLowerCase()] ?? m
  })
}

function asOfLabel(iso: string | null | undefined): string {
  const d = iso ? new Date(iso) : null
  return d && !Number.isNaN(d.getTime()) ? d.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' }) : 'unknown'
}

function deadline(iso: string | null | undefined): string {
  if (!iso) return 'No deadline listed'
  const d = new Date(`${iso}T12:00:00`)
  return Number.isNaN(d.getTime()) ? iso : `Due ${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}`
}

export interface NonprofitGrantsListProps {
  data?: FundingGrants
  isLoading?: boolean
  isError?: boolean
}

/** "Grants for nonprofits" on the Jobs and workforce story (#2835): compact list, one row per open grant. */
export default function NonprofitGrantsList({ data, isLoading, isError }: NonprofitGrantsListProps) {
  const items = data?.items ?? []
  return (
    <section aria-label="Grants for nonprofits" data-nonprofit-grants="" className="mt-4 rounded-lg border border-stone-200 bg-white p-4">
      <h2 className="font-display text-lg text-stone-900">
        Grants for nonprofits
        <HowCalculated caption={{ method: `${RULE} As of ${asOfLabel(data?.as_of)}. Source: Grants.gov.`, basis: null }} />
      </h2>
      {isLoading ? (
        <p className="mt-2 text-sm text-stone-500" aria-busy="true">Loading grants…</p>
      ) : isError ? (
        <p className="mt-2 text-sm text-stone-500">The grants could not be loaded right now.</p>
      ) : items.length === 0 ? (
        <p className="mt-2 text-sm text-stone-500">No open grants right now</p>
      ) : (
        <ul className="mt-2 divide-y divide-stone-100">
          {items.map((g) => (
            <li key={g.opportunity_id} className="py-2">
              {g.external_url ? (
                <a href={g.external_url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-stone-900 underline decoration-stone-300 hover:decoration-stone-700">
                  {plainTitle(g.title)}
                </a>
              ) : (
                <span className="text-sm font-medium text-stone-900">{plainTitle(g.title)}</span>
              )}
              <div className="mt-0.5 text-xs text-stone-500">
                {g.agency_name ? `${plainTitle(g.agency_name)} · ` : ''}
                {deadline(g.close_date)}
                {' · '}
                <span data-match-reason={g.match_reason}>{MATCH_LABEL[g.match_reason]}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

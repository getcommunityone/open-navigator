import HowCalculated from '../stance/HowCalculated'
import type { BusinessPrograms } from '../../api/fundingGrants'

const RULE =
  'Official federal business programs and state Manufacturing Extension Partnership centers confirmed from each ' +
  "agency's own page. When a state is picked, its centers appear first, then federal programs by agency and name. " +
  'The order is not a ranking. A listing is not an endorsement. ' +
  "Some states have no center on NIST's list and agencies whose sites block automated checks are left out."

function asOfLabel(iso: string | null | undefined): string | null {
  const d = iso ? new Date(iso) : null
  if (!d || Number.isNaN(d.getTime())) return null
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })
}

/** Allow only http(s) links from API data; never render javascript: or other schemes as href. */
export function safeHttpUrl(url: string | null | undefined): string | null {
  if (!url) return null
  const trimmed = url.trim()
  return /^https?:\/\//i.test(trimmed) ? trimmed : null
}

export interface BusinessProgramsListProps {
  stateName?: string | null
  data?: BusinessPrograms
  isLoading?: boolean
  isError?: boolean
}

/** "Help for businesses" on the Jobs and workforce story (#2836): official federal and state programs. */
export default function BusinessProgramsList({ stateName, data, isLoading, isError }: BusinessProgramsListProps) {
  const items = data?.items ?? []
  const asOf = asOfLabel(data?.as_of)
  const method = `${RULE}${asOf ? ` As of ${asOf}.` : ''}`
  return (
    <section aria-label="Help for businesses" data-business-programs="" className="mt-4 rounded-lg border border-stone-200 bg-white p-4">
      <h2 className="font-display text-lg text-stone-900">
        Help for businesses
        <HowCalculated caption={{ method, basis: null }} />
      </h2>
      {isLoading ? (
        <p className="mt-2 text-sm text-stone-500" aria-busy="true">Loading business programs…</p>
      ) : isError ? (
        <p className="mt-2 text-sm text-stone-500">The business programs could not be loaded right now.</p>
      ) : items.length === 0 ? (
        <p className="mt-2 text-sm text-stone-500">No business programs on record</p>
      ) : (
        <>
          <p className="mt-1 text-xs text-stone-500">A listing is not an endorsement.</p>
          <ul className="mt-2 divide-y divide-stone-100">
            {items.map((p) => {
              const href = safeHttpUrl(p.website_url)
              const levelLabel = p.level === 'state' ? (stateName ? `${stateName} center` : 'State program') : 'Federal program'
              return (
                <li key={p.program_id} className="py-2">
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-stone-900 underline decoration-stone-300 hover:decoration-stone-700">
                      {p.name}
                    </a>
                  ) : (
                    <span className="text-sm font-medium text-stone-900">{p.name}</span>
                  )}
                  <div className="mt-0.5 text-xs text-stone-500">
                    {p.agency}
                    {' · '}
                    <span data-program-level={p.level}>{levelLabel}</span>
                  </div>
                  {p.description ? (
                    <p className="mt-0.5 text-xs text-stone-600">{p.description}</p>
                  ) : null}
                </li>
              )
            })}
          </ul>
        </>
      )}
    </section>
  )
}

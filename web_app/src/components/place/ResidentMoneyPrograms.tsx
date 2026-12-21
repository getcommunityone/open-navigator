import { useQuery } from '@tanstack/react-query'
import {
  fetchMoneyPrograms,
  type MoneyProgram,
  type MoneyProgramCategory,
  type MoneyProgramSection,
} from '../../api/moneyPrograms'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const INCENTIVE_CATEGORIES = new Set<MoneyProgramCategory>([
  'incentive_or_rebate',
  'deduction_or_credit',
  'public_program',
])

const LICENSE_CATEGORIES = new Set<MoneyProgramCategory>([
  'short_term_rental',
  'boat_license',
  'gun_license',
  'license_or_fee',
])

const CATEGORY_LABEL: Record<MoneyProgramCategory, string> = {
  incentive_or_rebate: 'Rebate or incentive',
  deduction_or_credit: 'Tax deduction or credit',
  public_program: 'Public program',
  short_term_rental: 'Short-term rental (Airbnb / Vrbo)',
  boat_license: 'Boat license & registration',
  gun_license: 'Firearm license / permit',
  license_or_fee: 'License or fee',
}

export function splitMoneyPrograms(items: MoneyProgram[]) {
  return {
    incentives: items.filter((item) => INCENTIVE_CATEGORIES.has(item.category)),
    licenses: items.filter((item) => LICENSE_CATEGORIES.has(item.category)),
  }
}

function ProgramCard({ item }: { item: MoneyProgram }) {
  return (
    <article
      className="rounded-lg border border-gray-200 bg-white p-4"
      data-testid={`money-program-${item.program_key}`}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="text-base font-semibold text-gray-900">{item.program_name}</h4>
        <span className="rounded bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-700">
          {CATEGORY_LABEL[item.category]}
        </span>
      </div>
      {item.summary && <p className="mt-1.5 text-sm text-gray-700">{item.summary}</p>}
      <dl className="mt-3 space-y-1.5 text-sm text-gray-700">
        {item.eligibility && (
          <div>
            <dt className="inline font-semibold text-gray-900">Who qualifies: </dt>
            <dd className="inline">{item.eligibility}</dd>
          </div>
        )}
        {item.fees_text && (
          <div>
            <dt className="inline font-semibold text-gray-900">Fees or amounts: </dt>
            <dd className="inline">{item.fees_text}</dd>
          </div>
        )}
        {item.phone && (
          <div>
            <dt className="inline font-semibold text-gray-900">Phone: </dt>
            <dd className="inline">{item.phone}</dd>
          </div>
        )}
      </dl>
      {item.steps.length > 0 && (
        <details className="mt-3 text-sm text-gray-700">
          <summary className="cursor-pointer font-semibold text-teal-800">How to apply or renew</summary>
          <ol className="mt-2 list-decimal space-y-1 pl-5">
            {item.steps.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>
          {item.documents.length > 0 && (
            <div className="mt-2">
              <p className="font-semibold text-gray-900">Documents listed on the official page:</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {item.documents.map((doc, i) => (
                  <li key={i}>{doc}</li>
                ))}
              </ul>
            </div>
          )}
        </details>
      )}
      <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-600">
        <a
          href={item.portal_url || item.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="font-semibold text-teal-800 underline"
        >
          Official page
        </a>
        <span>Checked {item.checked_date}{item.stale ? ' (older than a year — verify on the official site)' : ''}</span>
        {item.scope === 'state' && item.state && <span>State program ({item.state})</span>}
      </p>
      {item.notes && <p className="mt-1 text-xs text-gray-600">{item.notes}</p>}
    </article>
  )
}

export function MoneyProgramsList({
  items,
  placeName,
  mode,
}: {
  items: MoneyProgram[]
  placeName: string
  mode: MoneyProgramSection
}) {
  if (items.length === 0) return null

  if (mode === 'entertainment') {
    return (
      <section className="mt-10" aria-labelledby="entertainment-licenses-heading" data-testid="entertainment-licenses">
        <h2 id="entertainment-licenses-heading" className="text-2xl font-bold text-gray-900">
          Boat and firearm licenses in {placeName}
        </h2>
        <p className="mt-1 text-sm text-gray-700">
          Official registration, permits and fees for boating and firearm licensing. Also listed under Where your taxes go.
        </p>
        <div className="mt-4 space-y-3">
          {items.map((item) => (
            <ProgramCard key={`${item.program_key}-${item.scope}`} item={item} />
          ))}
        </div>
        <p className="mt-3 text-xs text-gray-600">{NEUTRAL_LINE}</p>
      </section>
    )
  }

  const { incentives, licenses } = splitMoneyPrograms(items)
  return (
    <section className="mt-12" aria-labelledby="resident-money-programs-heading" data-testid="resident-money-programs">
      <h2 id="resident-money-programs-heading" className="text-2xl font-bold text-gray-900">
        Incentives, deductions and licenses in {placeName}
      </h2>
      <p className="mt-1 text-sm text-gray-700">
        Official local and state programs residents and small businesses can check: rebates, deductions, public funds, short-term rental fees, and boat or firearm licenses.
      </p>

      {incentives.length > 0 && (
        <div className="mt-6" data-testid="money-incentives-group">
          <h3 className="mb-3 text-lg font-bold text-gray-900">Tax incentives, deductions and public programs</h3>
          <div className="space-y-3">
            {incentives.map((item) => (
              <ProgramCard key={`${item.program_key}-${item.scope}`} item={item} />
            ))}
          </div>
        </div>
      )}

      {licenses.length > 0 && (
        <div className="mt-8" data-testid="money-licenses-group">
          <h3 className="mb-3 text-lg font-bold text-gray-900">Licenses, permits and fees</h3>
          <p className="mb-3 text-sm text-gray-700">
            Includes short-term rental registration and taxes (such as Airbnb or Vrbo), plus boat and firearm licenses (also shown under Events &amp; Entertainment).
          </p>
          <div className="space-y-3">
            {licenses.map((item) => (
              <ProgramCard key={`${item.program_key}-${item.scope}`} item={item} />
            ))}
          </div>
        </div>
      )}

      <p className="mt-4 text-xs text-gray-600">{NEUTRAL_LINE}</p>
    </section>
  )
}

export function ResidentMoneyPrograms({
  jurisdictionId,
  placeName,
  mode = 'money',
}: {
  jurisdictionId: string
  placeName: string
  mode?: MoneyProgramSection
}) {
  const { data } = useQuery({
    queryKey: ['money-programs', jurisdictionId, mode],
    queryFn: () => fetchMoneyPrograms({ jurisdiction_id: jurisdictionId, section: mode }),
    staleTime: 1000 * 60 * 10,
  })
  if (!data?.available || data.items.length === 0) return null
  return <MoneyProgramsList items={data.items} placeName={placeName} mode={mode} />
}

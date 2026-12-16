import { useQuery } from '@tanstack/react-query'
import { fetchFreeMedicine, type FreeMedicine, type FreeMedicineItem } from '../../api/freeMedicine'
import { safeUrl } from '../../api/homelessResources'
import HowCalculated from './HowCalculated'
import { FIRST_PROGRAMS, amountLabel, freeMedicineBasis, freeMedicineScopeLabel, freeMedicineState, latestPerProgram, type FreeMedicineState } from '../../utils/freeMedicine'

function Program({ item }: { item: FreeMedicineItem }) {
  const amount = amountLabel(item.amount)
  const source = safeUrl(item.source_url)
  const name = item.grantor_name?.trim() || `EIN ${item.grantor_ein}`
  return (
    <li className="np-item" data-free-medicine-item={`${item.grantor_ein}-${item.tax_year}`}>
      <p className="np-name">{name}</p>
      <p className="up-meta">
        {[item.company_name ? `By ${item.company_name}` : null, amount ? `${amount} in medicine, as filed` : 'No amount filed', `tax year ${item.tax_year}`]
          .filter(Boolean)
          .join(' · ')}
        {source && (
          <>
            {' · '}
            <a href={source} target="_blank" rel="noopener noreferrer">
              Return
            </a>
          </>
        )}
      </p>
    </li>
  )
}

export interface FreeMedicineViewProps {
  scopeLabel: string
  state: FreeMedicineState
  data: FreeMedicine | undefined
}

/**
 * Free medicine (#2945) on the Access to health care story: the drug-company patient assistance programs and the medicine
 * they report giving, by tax year, from their own returns. Amounts are as filed (usually at drug prices), so the panel
 * never ranks them with cash grants and says so behind the ⓘ. Nothing is invented: no rows, or a table not published
 * yet, says so plainly.
 */
export function FreeMedicineView({ scopeLabel, state, data }: FreeMedicineViewProps) {
  const items = latestPerProgram(data?.items ?? []).slice(0, FIRST_PROGRAMS)
  return (
    <div data-free-medicine="" data-free-medicine-state={state}>
      <p className="la-sub">
        Free medicine · {scopeLabel}
        {data && state === 'list' && <HowCalculated caption={{ basis: freeMedicineBasis(data) }} />}
      </p>
      {state === 'loading' && (
        <p className="sc-note" role="status">
          Loading free medicine programs…
        </p>
      )}
      {state === 'error' && <p className="sc-note">Free medicine programs could not be loaded right now.</p>}
      {state === 'unavailable' && <p className="sc-note">Free medicine programs are not available yet.</p>}
      {state === 'none' && (
        <p className="sc-note">
          No free medicine programs on record for {scopeLabel}.{data?.state_note ? ` ${data.state_note}` : ''}
        </p>
      )}
      {state === 'list' && (
        <>
          <p className="sc-note">Drug-company programs that give medicine free to patients who qualify. Ask your doctor or pharmacist about applying.</p>
          <ul className="np-list">
            {items.map((i) => (
              <Program key={`${i.grantor_ein}-${i.tax_year}`} item={i} />
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

/** The panel with its data: the state in scope, else national. */
export default function FreeMedicinePanel({ stateCode }: { stateCode?: string | null }) {
  const scopeLabel = freeMedicineScopeLabel(stateCode)
  const q = useQuery({
    queryKey: ['health', 'free-medicine', stateCode ?? ''],
    queryFn: () => fetchFreeMedicine(stateCode),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  return <FreeMedicineView scopeLabel={scopeLabel} state={freeMedicineState(q, q.data)} data={q.data} />
}

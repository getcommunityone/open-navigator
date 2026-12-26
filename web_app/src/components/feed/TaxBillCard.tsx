// Where your taxes go (moved from HomeV9): opens the real calculator, which asks for a place when none is known.
// No figure is shown on the card.
import { useState } from 'react'
import { useLocation as useLocationContext } from '../../contexts/LocationContext'
import MoneyGameModal from '../MoneyGameModal'

export default function TaxBillCard() {
  const { location } = useLocationContext()
  const [modal, setModal] = useState<null | 'estimate' | 'grandkids'>(null)
  return (
    <section aria-labelledby="feed-tax-h" className="rounded-2xl border border-teal-200 bg-emerald-50 p-4">
      <h2 id="feed-tax-h" className="font-display text-lg font-bold text-stone-900">
        Where your taxes go
      </h2>
      <p className="mt-1 text-sm text-stone-600">See what you pay in local taxes and what it pays for. About 90 seconds.</p>
      <button type="button" onClick={() => setModal('estimate')} className="mt-3 min-h-[44px] w-full rounded-full bg-[#0f766e] px-5 font-bold text-white hover:bg-[#115e59]">
        See my tax bill
      </button>
      <button type="button" onClick={() => setModal('grandkids')} className="mt-1 min-h-[44px] text-left text-sm font-semibold text-teal-800 underline">
        Or see how children here do as adults
      </button>
      <MoneyGameModal
        open={modal !== null}
        onClose={() => setModal(null)}
        stateCode={location?.state}
        city={location?.city || undefined}
        county={location?.county || undefined}
        requestedLabel={location?.city || location?.county || location?.state || undefined}
        initialStage={modal === 'grandkids' ? 'grandkids' : 'estimate'}
      />
    </section>
  )
}

// The reader's saved decisions and meetings (#5475, #5569): kept on this device and shown without an account. Each row
// opens our own page for it.
import { Link } from 'react-router-dom'
import { SAVED_NOTE, savedPath, useSavedDecisions } from '../../lib/savedDecisions'
import { formatRelativeDate } from '../../utils/relativeDate'
import { pressSave } from '../SaveDecisionButton'

// eslint-disable-next-line react-refresh/only-export-components
export const NO_SAVED = 'You haven’t saved a decision yet. Press Save on a clip in Reels, on a decision card, or at the top of a decision’s or a meeting’s page.'

export default function SavedDecisions() {
  const saved = useSavedDecisions()
  return (
    <section aria-labelledby="saved-decisions-h" data-testid="saved-decisions">
      <h2 id="saved-decisions-h" className="text-lg font-bold text-slate-900">Saved decisions and meetings</h2>
      <p className="mt-1 text-sm text-slate-600">{SAVED_NOTE}</p>
      {saved.length === 0 ? (
        <p className="mt-4 rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-slate-600">{NO_SAVED}</p>
      ) : (
        <ul className="mt-4 list-none space-y-2 p-0">
          {saved.map((d) => (
            <li key={d.id} className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white p-3">
              <div className="min-w-0 flex-1">
                <Link to={savedPath(d)} className="font-semibold text-slate-900 underline-offset-2 hover:underline">
                  {d.headline}
                </Link>
                <p className="text-sm text-slate-600">{[d.place, d.date ? formatRelativeDate(d.date) : ''].filter(Boolean).join(' · ')}</p>
              </div>
              <button
                type="button"
                className="min-h-[44px] shrink-0 rounded-lg border border-slate-300 bg-white px-3 text-sm font-semibold text-slate-800 hover:bg-slate-100"
                aria-label={`Take off your list: ${d.headline}`}
                onClick={() => pressSave(d)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

import { useEffect, useId, useState, type FormEvent } from 'react'
import { localIsoDate } from '../../utils/townFront'
import { badRange, presetOf, presetRange, realDay, type DatePreset, type DayRange } from '../../utils/searchDates'

const CONTROL = 'min-h-[44px] w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500'

/** Search's date filter (#4268). The two dates wait for their button, so a half-typed year never searches. */
export default function DateFilter({ range, onChange }: { range: DayRange | null; onChange: (next: DayRange | null) => void }) {
  const id = useId()
  const today = localIsoDate(new Date())
  const inForce = presetOf(range, today)
  const [picked, setPicked] = useState<DatePreset>(inForce)
  const [draft, setDraft] = useState<DayRange>(range ?? { from: '', to: '' })
  // The address changed some other way: a chip, Back, or Clear all.
  useEffect(() => {
    setPicked(presetOf(range, today))
    setDraft(range ?? { from: '', to: '' })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [range?.from, range?.to])

  const pick = (next: DatePreset) => {
    setPicked(next)
    if (next === 'any') onChange(null)
    else if (next !== 'custom') onChange(presetRange(next, today))
  }
  const wrong = badRange(draft)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const days = { from: realDay(draft.from), to: realDay(draft.to) }
    if (!wrong) onChange(days.from || days.to ? days : null)
  }

  return (
    <div data-testid="search-date-filter">
      <label htmlFor={`${id}-preset`} className="mb-2 block text-sm font-medium text-gray-700">
        Date
      </label>
      <select id={`${id}-preset`} value={picked} onChange={(e) => pick(e.target.value as DatePreset)} className={CONTROL}>
        <option value="any">Any time</option>
        <option value="month">Past 30 days</option>
        <option value="year">This year</option>
        <option value="custom">Choose dates</option>
      </select>
      {picked === 'custom' && (
        <form onSubmit={submit} className="mt-3 space-y-3" noValidate>
          {(['from', 'to'] as const).map((end) => (
            <div key={end}>
              <label htmlFor={`${id}-${end}`} className="mb-1 block text-sm text-gray-700">
                {end === 'from' ? 'From' : 'To'}
              </label>
              <input
                id={`${id}-${end}`}
                type="date"
                value={draft[end]}
                onChange={(e) => setDraft((d) => ({ ...d, [end]: e.target.value }))}
                aria-invalid={wrong || undefined}
                aria-describedby={wrong ? `${id}-wrong` : undefined}
                className={CONTROL}
              />
            </div>
          ))}
          {wrong && (
            <p id={`${id}-wrong`} role="alert" className="text-sm text-red-700">
              The end date is before the start date.
            </p>
          )}
          <button
            type="submit"
            disabled={wrong}
            className="min-h-[44px] w-full rounded-lg border border-teal-700 px-4 py-2 text-sm font-semibold text-teal-800 hover:bg-teal-50 disabled:opacity-60"
          >
            Use these dates
          </button>
        </form>
      )}
    </div>
  )
}

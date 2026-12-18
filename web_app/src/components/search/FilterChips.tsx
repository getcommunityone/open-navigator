import { X } from 'lucide-react'
import type { FilterChip } from '../../utils/searchUrl'

/** Every filter in force (#4267). The whole chip is the button that takes it off. */
export default function FilterChips({ chips, onClearAll }: { chips: FilterChip[]; onClearAll: () => void }) {
  if (chips.length === 0) return null
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Filters in use" data-testid="filter-chips">
      {chips.map((c) => (
        <button
          key={c.key}
          type="button"
          onClick={c.remove}
          aria-label={`Remove ${c.label}`}
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl border border-teal-700 bg-teal-50 px-3 py-1 text-left text-sm font-medium text-teal-900 hover:bg-teal-100 sm:min-h-[36px]"
        >
          <span>{c.label}</span>
          <X className="h-4 w-4 shrink-0" aria-hidden="true" />
        </button>
      ))}
      {chips.length > 1 && (
        <button
          type="button"
          onClick={onClearAll}
          className="min-h-[44px] px-2 text-sm font-semibold text-teal-800 underline underline-offset-4 sm:min-h-[36px]"
        >
          Clear all
        </button>
      )}
    </div>
  )
}

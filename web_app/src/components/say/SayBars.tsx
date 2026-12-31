// A list of bars you can press (#5567): the subjects on a phone, and the companies at every width. A pressed bar opens the
// meetings behind it, right under it.
import { useId, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import { fmt } from '../../utils/stanceGame'
import SayMeetings, { MORE } from './SayMeetings'
import { SAY_TEAL } from './sayWords'

type Item = DataCenterCommentMetrics['concerns'][number]

export default function SayBars({ kind, items, state, townId = null, bars, first = 12, more }: { kind: 'concern' | 'company'; items: Item[]; state: string | null; townId?: string | null; /** False where too few meetings were read: the counts alone. */ bars: boolean; first?: number; /** "companies": what the button that shows the rest names. */ more?: string }) {
  const [open, setOpen] = useState<string | null>(null)
  const [all, setAll] = useState(false)
  const id = useId()
  const max = Math.max(1, ...items.map((i) => i.count))
  const shown = all ? items : items.slice(0, first)
  return (
    <>
      <ul className="m-0 list-none p-0" data-testid={`wps-${kind}-bars`}>
        {shown.map((i) => {
          const isOpen = open === i.key
          return (
            <li key={i.key}>
              <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={isOpen ? `${id}-${i.key}` : undefined}
                onClick={() => setOpen(isOpen ? null : i.key)}
                className={`block min-h-[48px] w-full rounded-lg px-1 py-1.5 text-left hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-700 ${isOpen ? 'bg-teal-50' : ''}`}
              >
                <span className="flex items-center justify-between gap-2 text-sm">
                  <span className="font-semibold text-stone-900">{i.label}</span>
                  <span className="inline-flex flex-none items-center gap-1 font-semibold tabular-nums text-stone-900">
                    {fmt(i.count)}
                    <span className="sr-only"> {i.count === 1 ? 'speaker' : 'speakers'}. See the meetings.</span>
                    <ChevronDown size={16} aria-hidden="true" className={isOpen ? 'rotate-180' : ''} />
                  </span>
                </span>
                {bars && (
                  <span className="mt-1 block h-2.5 overflow-hidden rounded-full bg-stone-100" aria-hidden="true">
                    <span className="block h-full rounded-full" style={{ width: `${(100 * i.count) / max}%`, background: SAY_TEAL }} />
                  </span>
                )}
              </button>
              {isOpen && (
                <div id={`${id}-${i.key}`} className="mb-2 rounded-xl border border-stone-200 bg-white p-3">
                  <SayMeetings kind={kind} itemKey={i.key} state={state} townId={townId} />
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {!all && items.length > first && (
        <button type="button" className={`mt-2 ${MORE}`} onClick={() => setAll(true)}>
          Show all {items.length}{more ? ` ${more}` : ''}
        </button>
      )}
    </>
  )
}

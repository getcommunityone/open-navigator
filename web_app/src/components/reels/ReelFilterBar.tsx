// The choice that is on (#5589), in the tabs' place: what it is, how many clips it has, a way to change it, and Clear.
import { X } from 'lucide-react'
import { clipCount } from '../../utils/reelChoice'

const button = 'inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1 rounded-lg px-3 text-[15px] font-bold'

export default function ReelFilterBar({ kind, name, total, change, changeId, onChange, onClear }: {
  /** "Topic", "Place", "State", "Meeting" or "Search". */
  kind: string
  /** Null until the clips that name it are here. */
  name: string | null
  total: number | null
  /** The button that opens where another one is chosen: "Topics", "Map" or "Search". Null leaves it out. */
  change?: string | null
  /** That button's id, for a page that gives it the keyboard. */
  changeId?: string
  onChange?: () => void
  onClear: () => void
}) {
  return (
    <div role="group" aria-label="Clips chosen" className="flex shrink-0 items-center gap-2 px-3 py-1.5" data-testid="reel-filter-bar">
      <p role="status" className="min-w-0 flex-1 leading-tight text-white">
        <span className="block text-sm font-semibold text-amber-300">{kind}</span>
        <span className="line-clamp-3 text-[15px]">
          {name && <strong className="font-bold">{name}</strong>}
          {name && total !== null && ', '}
          {total !== null && clipCount(total)}
        </span>
      </p>
      {change && <button type="button" id={changeId} onClick={onChange} className={`${button} border border-white/40 text-white hover:bg-[#292524]`}>{change}</button>}
      <button type="button" onClick={onClear} aria-label="Clear: back to the clips you left" className={`${button} bg-white text-stone-900 hover:bg-stone-200`}>
        Clear<X size={16} aria-hidden="true" />
      </button>
    </div>
  )
}

// The picture of what people bring up (#5567): one circle a subject, its area the speakers who raised it. Press one to list
// its meetings. Drawn on a wide screen only; a phone gets the same subjects as a plain list (SayBars).
import { useMemo } from 'react'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import { count, fmtShare, NAME_FITS, placeCircles, SAY_TEAL } from './sayWords'
import { fmt } from '../../utils/stanceGame'

const W = 700
const H = 460
const pct = (n: number, of: number) => `${(100 * n) / of}%`

export default function SayPicture({ items, picked, onPick }: { items: DataCenterCommentMetrics['concerns']; picked: string | null; onPick: (key: string) => void }) {
  const placed = useMemo(() => placeCircles(items, W, H), [items])
  const by = new Map(items.map((i) => [i.key, i]))
  return (
    <div className="relative w-full overflow-hidden rounded-xl bg-[#f0fdfa]" style={{ aspectRatio: `${W} / ${H}` }} data-testid="wps-picture">
      {placed.map((c) => {
        const i = by.get(c.key)!
        const on = c.key === picked
        const inside = c.r >= NAME_FITS
        const name = <span className={`block text-[13px] font-semibold leading-tight ${inside ? 'px-2' : 'mt-1 text-stone-900'}`}>{i.label}</span>
        return (
          <button
            key={c.key}
            type="button"
            aria-pressed={on}
            aria-label={`${i.label}: ${count(i.count, 'speaker')}. List the meetings.`}
            title={i.share == null ? undefined : `${i.label}: ${count(i.count, 'speaker')}, ${fmtShare(i.share)}`}
            onClick={() => onPick(c.key)}
            className="group absolute flex flex-col items-center justify-center rounded-full text-center focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
            style={{ left: pct(c.x - c.room, W), top: pct(c.y - c.room, H), width: pct(2 * c.room, W), aspectRatio: '1' }}
          >
            <span
              className={`flex flex-none flex-col items-center justify-center rounded-full border-2 ${on ? 'text-white' : 'bg-white text-teal-900 group-hover:bg-teal-50'}`}
              style={{ width: pct(c.r, c.room), aspectRatio: '1', borderColor: SAY_TEAL, ...(on ? { background: SAY_TEAL } : {}) }}
            >
              <span className={`font-bold tabular-nums leading-none ${inside ? 'mb-0.5 text-xl' : 'text-xs'}`}>{fmt(i.count)}</span>
              {inside && name}
            </span>
            {!inside && name}
          </button>
        )
      })}
    </div>
  )
}

// Which of the reader's towns the clips are from (#5710): one pill for each, and all of them together. On the Reels page and in
// the Topic map, so the reader always sees whose clips these are.
import { useEffect, useRef } from 'react'
import type { ReelPlace } from '../../utils/reels'

const pill = (on: boolean) =>
  `min-h-[44px] shrink-0 whitespace-nowrap rounded-full border px-4 text-[15px] font-bold ${on ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-white/40 text-stone-100 hover:bg-white/10'}`

export default function TownPills({ places, picked, onPick, block, topics = false, className = '' }: {
  /** The reader's own, at least one. */
  places: readonly ReelPlace[]
  /** The id of the one chosen; null for all of them; undefined when the clips are of none of them. */
  picked: string | null | undefined
  onPick: (id: string | null) => void
  /** Signed in only (#6101): the clips around the reader's own home, first in the row (#5624). */
  block?: { on: boolean; onPick: () => void }
  /** The whole list holds followed topics too: with one town, it still needs its own pill. */
  topics?: boolean
  className?: string
}) {
  const row = useRef<HTMLDivElement>(null)
  // The one that is on is never cut off at a phone's edge.
  useEffect(() => {
    row.current?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }, [picked, block?.on])
  return (
    <div ref={row} role="group" aria-label="Whose clips" data-testid="town-pills" className={`flex min-w-0 gap-2 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${className}`}>
      {block && (
        <button type="button" aria-pressed={block.on} onClick={block.onPick} className={pill(block.on)}>My block</button>
      )}
      {(places.length > 1 || topics) && (
        <button type="button" aria-pressed={picked === null} onClick={() => onPick(null)} className={pill(picked === null)}>
          {places.length === 1 ? 'My town and topics' : `All my ${places.every((p) => p.town) ? 'towns' : 'places'}`}
        </button>
      )}
      {places.map((p) => (
        <button key={p.id} type="button" aria-pressed={picked === p.id} onClick={() => onPick(p.id)} className={pill(picked === p.id)}>
          {p.name ?? 'A place you follow'}
        </button>
      ))}
    </div>
  )
}

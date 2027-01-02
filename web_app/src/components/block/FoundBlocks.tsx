// The blocks at a corner, or the one an address is in (#6107): a street map with each block outlined, and under it the same
// blocks as buttons, each by its side of the corner and its streets. A reader at a corner picks theirs; an address needs no pick.
import { lazy, Suspense, useMemo, type ReactNode } from 'react'
import { streetsOf, viewOf, type FoundBlock, type FoundPlace } from '../../utils/cornerPicture'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { homeOf } from '../../utils/savedHome'
import { BLOCK, CORNER, HOME, PICKED } from './foundColors'

// Leaflet only loads once there is a block to show.
const FoundMap = lazy(() => import('./FoundMap'))

const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)
/** Its streets, or its Census number when we can't tell them. */
const called = (b: FoundBlock) => (b.name ? streetsOf(b.name) : `Census block ${b.geoid.slice(11)}`)

/** It opens under the box: bring the reader to it, screen reader included. */
const bringIntoView = (el: HTMLElement | null) => {
  el?.focus({ preventScroll: true })
  el?.scrollIntoView({ block: 'start' })
}

export default function FoundBlocks({ place, picked, busy = false, arrive = true, onPick, children }: { place: FoundPlace; /** The block chosen, by its code. */ picked: string | null; busy?: boolean; /** Bring the reader to it: not for a saved home, which is there when the page opens. */ arrive?: boolean; onPick: (block: FoundBlock) => void; /** Under the map. */ children?: ReactNode }) {
  const blocks = place.blocks ?? []
  const corner = place.kind === 'corner'
  const view = useMemo(() => viewOf(place), [place])
  const home = homeOf(place)
  const many = blocks.length > 1
  const title = !corner ? `Your block: ${called(blocks[0]!)}` : many ? `Which of these ${blocks.length} blocks is yours?` : 'Is this your block?'
  const legend: LegendItem[] = corner
    ? [{ key: 'block', label: 'A block at this corner', color: BLOCK }, { key: 'picked', label: 'Your pick', color: PICKED }, { key: 'corner', label: 'The corner', color: CORNER, shape: 'dot' }]
    : [...(home ? [{ key: 'home', label: 'Your home', color: HOME, shape: 'dot' as const }] : []), { key: 'picked', label: 'Your block', color: PICKED, shape: 'line' }]
  const list = corner && (
    <ol className="mt-3 list-none space-y-2 p-0" aria-label={`Blocks at ${place.label}`}>
      {blocks.map((b, i) => (
        <li key={b.geoid}>
          <button
            type="button"
            disabled={busy}
            aria-pressed={picked === b.geoid}
            onClick={() => onPick(b)}
            className={`flex min-h-[44px] w-full items-center gap-3 rounded-xl border-2 px-3 py-2 text-left ${picked === b.geoid ? 'border-amber-600 bg-amber-50' : 'border-teal-800 bg-white hover:bg-teal-50'}`}
          >
            <span aria-hidden="true" className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-gray-900 text-base font-bold text-white">{i + 1}</span>
            <span>
              <span className="block font-bold text-gray-900">{b.side ? `${capital(b.side)} of the corner` : called(b)}</span>
              <span className="block text-gray-700">{called(b)}</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  )
  return (
    <section data-found-blocks ref={arrive ? bringIntoView : undefined} tabIndex={-1} aria-label={title} className="scroll-mt-20 outline-none">
      {view ? (
        <ChartFrame title={title} titleAs="h2" titleClassName="text-xl font-bold text-gray-900" legend={legend} caption={place.label} source="Block outlines: U.S. Census Bureau. We don’t store your pick.">
          <Suspense fallback={<p role="status" className="mt-2 flex h-[min(60vh,440px)] items-center justify-center rounded-xl bg-stone-100 text-gray-700">Opening the map…</p>}>
            <FoundMap
              view={view}
              home={home}
              picked={picked}
              busy={busy}
              label={`Map of ${many ? 'the blocks' : 'the block'} at ${place.label}`}
              onPick={(geoid) => onPick(blocks.find((b) => b.geoid === geoid)!)}
            />
          </Suspense>
        </ChartFrame>
      ) : (
        <>
          <h2 className="text-xl font-bold text-gray-900">{title}</h2>
          <p className="text-gray-700">{place.label}</p>
        </>
      )}
      {list}
      {children}
    </section>
  )
}

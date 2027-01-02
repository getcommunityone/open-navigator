// The blocks at a corner, or the one an address is in (#6107): a small picture with the street names on it, and under it the same
// blocks as buttons, each by its side of the corner and its streets. A reader at a corner picks theirs; an address needs no pick.
import { pictureOf, SIZE, streetsOf, type FoundBlock, type FoundPlace } from '../../utils/cornerPicture'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'

const BLOCK = '#0f766e'
const PICKED = '#d97706'
const STREET = '#78716c'
const INK = '#1f2937'
const STREET_KEY: LegendItem = { key: 'street', label: 'Street', color: STREET, shape: 'line' }

const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)
/** Its streets, or its Census number when we can't tell them. */
const called = (b: FoundBlock) => (b.name ? streetsOf(b.name) : `Census block ${b.geoid.slice(11)}`)

/** It opens under the box: bring the reader to it, screen reader included. */
const bringIntoView = (el: HTMLElement | null) => {
  el?.focus({ preventScroll: true })
  el?.scrollIntoView({ block: 'start' })
}

export default function FoundBlocks({ place, picked, busy = false, onPick }: { place: FoundPlace; /** The block chosen, by its code. */ picked: string | null; busy?: boolean; onPick: (block: FoundBlock) => void }) {
  const blocks = place.blocks ?? []
  const corner = place.kind === 'corner'
  const picture = pictureOf(place)
  const many = blocks.length > 1
  const title = !corner ? `Your block: ${called(blocks[0]!)}` : many ? `Which of these ${blocks.length} blocks is yours?` : 'Is this your block?'
  const legend: LegendItem[] = corner
    ? [{ key: 'block', label: 'A block at this corner', color: BLOCK }, { key: 'picked', label: 'Your pick', color: PICKED }, { key: 'corner', label: 'The corner', color: INK, shape: 'dot' }, STREET_KEY]
    : [{ key: 'picked', label: 'Your block', color: PICKED }, STREET_KEY]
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
    <section data-found-blocks ref={bringIntoView} tabIndex={-1} aria-label={title} className="scroll-mt-20 outline-none">
      {picture ? (
        <ChartFrame title={title} titleAs="h2" titleClassName="text-xl font-bold text-gray-900" legend={legend} caption={place.label} source="Block and street lines: U.S. Census Bureau. We don’t store your pick.">
          <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="mt-2 block w-full max-w-[440px] rounded-xl bg-stone-100" role="img" aria-label={`Map of ${many ? 'the blocks' : 'the block'} at ${place.label}, north at the top`}>
            {picture.blocks.map((b) => {
              const on = !corner || picked === b.geoid
              return (
                <path
                  key={b.geoid}
                  d={b.path}
                  fill={on ? PICKED : BLOCK}
                  fillOpacity={on ? 0.4 : 0.16}
                  stroke={on ? PICKED : BLOCK}
                  strokeWidth={2}
                  className={corner && !busy ? 'cursor-pointer' : undefined}
                  onClick={corner && !busy ? () => onPick(blocks.find((x) => x.geoid === b.geoid)!) : undefined}
                />
              )
            })}
            <g className="pointer-events-none">
              {picture.streets.map((s) => <path key={s.name} d={s.path} fill="none" stroke={STREET} strokeWidth={3} strokeLinecap="round" />)}
              {picture.corner && <circle cx={picture.corner[0]} cy={picture.corner[1]} r={7} fill={INK} stroke="#fff" strokeWidth={2} />}
              {picture.labels.map((l) => (
                <text key={l.name} transform={`translate(${l.at[0]} ${l.at[1]}) rotate(${l.angle})`} textAnchor="middle" dominantBaseline="central" fontSize={14} fontWeight={700} fill={INK} stroke="#fff" strokeWidth={4} paintOrder="stroke">
                  {l.name}
                </text>
              ))}
              {corner && picture.blocks.map((b, i) => (
                <g key={b.geoid}>
                  <circle cx={b.at[0]} cy={b.at[1]} r={17} fill="#111827" stroke="#fff" strokeWidth={2} />
                  <text x={b.at[0]} y={b.at[1]} textAnchor="middle" dominantBaseline="central" fontSize={18} fontWeight={700} fill="#fff">{i + 1}</text>
                </g>
              ))}
            </g>
          </svg>
        </ChartFrame>
      ) : (
        <>
          <h2 className="text-xl font-bold text-gray-900">{title}</h2>
          <p className="text-gray-700">{place.label}</p>
        </>
      )}
      {list}
    </section>
  )
}

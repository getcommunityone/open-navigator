import type { SidesKpi } from './questionReads'
import HowCalculated from '../stance/HowCalculated'

const fmt = (n: number | null) => (n == null ? '—' : n.toLocaleString('en-US'))

/**
 * #3179: the left column's sides row, under the meeting counts. #3286: the people who spoke for and against the question shown, from the
 * reads' speaker counts (the meeting counts are behind the ⓘ). Was: the meetings where the public took a side, each with the map's own swatch, for the place in scope or the one pointed at. The
 * three cells sit in the same three columns as the counts above and the rows below, so the column reads as one grid. A
 * place with no meeting read shows "—" (never 0); under All questions the caller passes null and nothing is drawn.
 */
export default function SidesKpiRow({ sides }: { sides: SidesKpi | null | undefined }) {
  if (!sides) return null
  const cell = (key: string, value: number | null, label: string, color: string | null) => (
    <span className="flex min-w-0 items-baseline gap-1.5" data-side={key}>
      {color ? (
        <span aria-hidden="true" className="inline-block h-3 w-3 shrink-0 self-center rounded-sm" style={{ background: color }} data-swatch={color} />
      ) : null}
      <span className="text-lg font-bold leading-none text-stone-900" data-side-value="">
        {fmt(value)}
      </span>
      <span className="truncate text-sm leading-tight text-stone-700">{label}</span>
    </span>
  )
  return (
    <div className="mt-2 border-t border-stone-200 pt-1.5" data-sides-kpi="" data-read={sides.read ? 'yes' : 'no'} title={sides.words}>
      <p className="m-0 truncate text-sm leading-snug text-stone-700" data-sides-label="" aria-hidden="true">
        {sides.heading ?? (sides.read ? `People who spoke at meetings we read in ${sides.place}:` : `No meetings read in ${sides.place} yet`)}
      </p>
      <span className="sr-only">{sides.words}</span>
      <div className={`mt-1 grid gap-x-3 ${sides.cells ? 'grid-cols-3' : 'grid-cols-2'}`} aria-hidden="true">
        {/* No colour without data (AGENTS.md): a place with nothing read gets no swatches. */}
        {sides.cells ? (
          // #3195: the votes or divergence layer's own cells, each with the map's swatch.
          sides.cells.map((c) => <span key={c.key} className="contents">{cell(c.key, c.value, c.label, c.color)}</span>)
        ) : (
          <>
            {/* #3286: people who spoke (the API's public_speakers_*), not meetings; the meeting counts are behind the ⓘ. */}
            {cell('against', sides.speakersAgainst ?? null, 'spoke against', sides.read ? sides.againstColor : null)}
            {cell('for', sides.speakersFor ?? null, 'spoke for', sides.read ? sides.forColor : null)}
          </>
        )}
      </div>
      {sides.basis ? (
        <p className="m-0 mt-1 text-xs text-stone-600" data-sides-info="">
          How this is counted <HowCalculated caption={{ basis: sides.basis }} />
        </p>
      ) : null}
    </div>
  )
}

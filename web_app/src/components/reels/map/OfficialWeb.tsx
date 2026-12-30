// The officials of one meeting as circles, joined where two spoke on the same decision (#5623, after the owner's prototypes).
// The circles are buttons, so they work with a keyboard and a finger, and their words keep their size on a phone. A line can be
// pressed too; with a keyboard, the same pairs are buttons beside the picture. Nothing moves by itself.
import type { CSSProperties } from 'react'
import ChartFrame, { Swatch, type LegendItem } from '../../chart/ChartFrame'
import { initials } from '../../../utils/reelMap'
import { between, circleSize, decisions, fullName, hasRoom, lineWidth, shortName, shortRole, spot, webTitle, wordsAbove, type OfficialWeb as Web, type Tie } from '../../../utils/officialWeb'
import { DARK_FRAME, PERSON, PERSON_ON, TIE } from './mapColors'

/** The picture's height for `n` circles, and the room round the ring for the words under and over the outer ones. */
const tall = (n: number) => (n <= 2 ? 230 : n <= 4 ? 340 : n <= 6 ? 390 : n <= 8 ? 460 : 480)
const [TOP, BOTTOM, SIDE] = [82, 80, 56]
/** The ring's width on a 390 px phone, where numbers have the least room. */
const PHONE_WIDTH = 244

/** Whether the counts differ, so a size means something. */
const vary = (all: readonly { moments: readonly unknown[] }[]) => new Set(all.map((x) => x.moments.length)).size > 1

function Key({ items, heard }: { items: readonly LegendItem[]; heard: boolean }) {
  return (
    <ul aria-label="Legend" className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0">
      {items.map((it) => (
        <li key={it.key} className="inline-flex items-center gap-1.5"><Swatch item={it} />{it.label}</li>
      ))}
      {heard && (
        <li className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="h-[11px] w-[11px] shrink-0 rounded-full border-2 border-dashed" style={{ borderColor: PERSON }} />
          Name as heard in the meeting; spelling may be wrong
        </li>
      )}
    </ul>
  )
}

export default function OfficialWeb({ web, total, picked, onPick }: {
  web: Web
  /** Every decision of the meeting we have as a clip. */
  total: number
  /** The key of the person, the office or the line that is chosen. */
  picked: string | null
  onPick: (key: string | null) => void
}) {
  const { ring, ties } = web
  const n = ring.length
  const at = new Map(ring.map((p, i) => [p.key, spot(i, n)]))
  const seat = new Map(ring.map((p, i) => [p.key, i]))
  const mostClips = Math.max(...ring.map((p) => p.moments.length))
  const mostShared = Math.max(0, ...ties.map((t) => t.moments.length))
  const tie = ties.find((t) => t.key === picked)
  const person = ring.find((p) => p.key === picked)
  const lit = (t: Tie) => t === tie || (person !== undefined && (t.a === person || t.b === person))
  const choosing = Boolean(tie || person)
  const near = new Set(ties.filter(lit).flatMap((t) => [t.a.key, t.b.key]))
  // The chosen lines go last, over the others.
  const drawn = [...ties].sort((a, b) => Number(lit(a)) - Number(lit(b)))
  const legend: LegendItem[] = [
    { key: 'person', label: vary(ring) ? 'Number: decisions they spoke on; bigger circle for more' : 'Number: decisions they spoke on', color: PERSON, shape: 'dot' },
    ...(ties.length > 0
      ? [{ key: 'tie', label: vary(ties) ? 'Line: spoke on the same decision; thicker for more' : 'Line: spoke on the same decision', color: TIE, shape: 'line' as const }]
      : []),
    ...(choosing ? [{ key: 'on', label: 'The one you chose', color: PERSON_ON, shape: 'dot' as const }] : []),
  ]
  // From the one chosen outwards, so the numbers fan out.
  const ends = (t: Tie) => {
    const [a, b] = [at.get(t.a.key)!, at.get(t.b.key)!]
    return t.b === person ? ([b, a] as const) : ([a, b] as const)
  }
  // Lines across the ring meet in the middle, so their numbers sit nearer one end.
  const share = (t: Tie) => {
    if (person) return 0.6
    const apart = Math.abs(seat.get(t.a.key)! - seat.get(t.b.key)!)
    return apart === 1 || apart === n - 1 || tie ? 0.5 : 0.32
  }
  const circles = ring.map((p) => ({ ...at.get(p.key)!, size: circleSize(p.moments.length, mostClips, n) }))
  // With many lines the numbers would cover each other: they show for the lines of the one chosen, where there is room. The
  // list beside the picture has them all.
  const numbers = (choosing ? drawn.filter(lit) : ties.length <= 6 && mostShared > 1 ? drawn : [])
    .map((t) => ({ t, p: between(...ends(t), share(t)) }))
    .filter(({ p }) => hasRoom(p, circles, PHONE_WIDTH, tall(n) - TOP - BOTTOM))
  return (
    <ChartFrame title={webTitle(web, total)} titleAs="h3" legend={<Key items={legend} heard={ring.some((p) => p.heard)} />} {...DARK_FRAME}>
      <div
        data-testid="official-web"
        className="relative my-3 overflow-hidden rounded-2xl border border-[#2c3a38] bg-[radial-gradient(circle_at_50%_45%,#1b3b37_0%,#13211f_55%,#0f1a19_100%)]"
        style={{ height: tall(n) }}
      >
        <div className="absolute mx-auto max-w-[460px]" style={{ top: TOP, bottom: BOTTOM, left: SIDE, right: SIDE }}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" className="absolute inset-0 h-full w-full overflow-visible">
            {drawn.map((t) => {
              const [a, b] = ends(t)
              const line = { x1: a.x, y1: a.y, x2: b.x, y2: b.y, vectorEffect: 'non-scaling-stroke' as const }
              return (
                <g key={t.key} data-testid="official-line" className="group cursor-pointer" onClick={() => onPick(t.key === picked ? null : t.key)}>
                  <line {...line} stroke="transparent" strokeWidth={18} />
                  <line
                    {...line}
                    stroke={t === tie ? PERSON_ON : TIE}
                    strokeWidth={lineWidth(t.moments.length, mostShared, ties.length)}
                    strokeLinecap="round"
                    strokeOpacity={lit(t) ? 0.95 : choosing ? 0.12 : 0.25 + (0.4 * t.moments.length) / mostShared}
                    className="transition-[stroke-opacity] duration-200 group-hover:[stroke-opacity:1] motion-reduce:transition-none"
                  />
                </g>
              )
            })}
          </svg>
          {numbers.map(({ t, p }) => (
            <span
              key={t.key}
              aria-hidden="true"
              data-testid="official-line-number"
              className="pointer-events-none absolute grid h-[26px] min-w-[26px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-2 bg-[#0f1a19] px-1 text-sm font-bold tabular-nums text-white"
              style={{ left: `${p.x}%`, top: `${p.y}%`, borderColor: t === tie ? PERSON_ON : TIE }}
            >
              {t.moments.length}
            </span>
          ))}
          {ring.map((p) => {
            const { x, y } = at.get(p.key)!
            const size = circleSize(p.moments.length, mostClips, n)
            const on = p === person || p.key === tie?.a.key || p.key === tie?.b.key
            const faded = choosing && !on && !near.has(p.key)
            const color = on ? PERSON_ON : PERSON
            const words: CSSProperties = wordsAbove(y, n) ? { bottom: size / 2 + 5 } : { top: size / 2 + 5 }
            return (
              <button
                key={p.key}
                type="button"
                data-testid="official-circle"
                aria-pressed={on}
                aria-label={`${fullName(p)}${p.heard ? '' : `, ${p.role}`}, ${decisions(p.moments.length)}${p.heard ? ', name as heard in the meeting' : ''}`}
                onClick={() => onPick(p.key === picked ? null : p.key)}
                className={`group absolute h-0 w-0 transition-opacity duration-200 focus:outline-none motion-reduce:transition-none ${faded ? 'opacity-35 hover:opacity-100 focus-visible:opacity-100' : ''}`}
                style={{ left: `${x}%`, top: `${y}%` }}
              >
                {on && (
                  <span
                    aria-hidden="true"
                    className="absolute rounded-full border border-amber-200/70 bg-amber-300/15"
                    style={{ width: size + 22, height: size + 22, left: -size / 2 - 11, top: -size / 2 - 11 }}
                  />
                )}
                <span
                  aria-hidden="true"
                  className={`absolute grid place-items-center rounded-full text-[17px] font-bold text-white group-hover:brightness-125 group-focus-visible:outline group-focus-visible:outline-[3px] group-focus-visible:outline-offset-2 group-focus-visible:outline-white ${p.heard ? 'border-2 border-dashed' : 'border-[3px]'}`}
                  data-face=""
                  style={{
                    width: size, height: size, left: -size / 2, top: -size / 2, borderColor: color,
                    background: 'linear-gradient(160deg,#17605a,#0d2f2c)', boxShadow: `0 0 0 4px #13211f, 0 0 20px ${color}40`,
                  }}
                >
                  {initials(p.name)}
                </span>
                <span
                  aria-hidden="true"
                  className="absolute grid h-[22px] min-w-[22px] place-items-center rounded-full border-2 border-[#13211f] px-1 text-[13px] font-bold tabular-nums text-stone-900"
                  style={{ left: size * 0.36 - 9, top: -size * 0.36 - 13, background: color }}
                >
                  {p.moments.length}
                </span>
                <span aria-hidden="true" className="absolute left-0 flex w-max max-w-[124px] -translate-x-1/2 flex-col items-center leading-tight" style={words}>
                  <span className={`rounded-full px-2 py-0.5 text-sm font-bold ${on ? 'bg-[#fcd34d] text-stone-900' : 'bg-[#0c1413]/85 text-white'}`}>{shortName(p)}</span>
                  <span className="mt-0.5 whitespace-nowrap rounded bg-[#13211f]/70 px-1 text-[13px] text-stone-300">{shortRole(p.role)}</span>
                </span>
              </button>
            )
          })}
        </div>
      </div>
    </ChartFrame>
  )
}

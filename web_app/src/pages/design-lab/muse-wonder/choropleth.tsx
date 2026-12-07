// #2116 round 18 (owner: redraw the stance map): one colour per state for one measure, the share of people who took a
// side that were against. Replaces the waffle of squares on the lab page only; the production StoryStatesMap is unchanged.
// Every colour comes from the same by-state rows the waffle used. A state with too few people on a side stays uncoloured.
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { feature } from 'topojson-client'
import { geoPath } from 'd3-geo'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import { BOX_COLORS } from '../../../components/home/storyColors'
import type { StateQuote } from '../../../components/home/StoryStatesMap'
import { highlightSnippet } from '../../../lib/highlight'
import { humanDate } from './data'

export interface StanceRow { state_code: string; meetings: number; speakers_against: number; speakers_for: number; speakers_question?: number; speakers_neutral?: number }

/** Fewer people than this on a side, and a state isn't coloured: one or two voices can't stand for a state. */
export const MIN_SIDED = 5
const PAPER = '#F1EEE8'
const SPLIT = '#E3DDD3'

function mix(a: string, b: string, t: number): string {
  const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16))
  const [x, y] = [p(a), p(b)]
  return `#${x.map((v, i) => Math.round(v + (y[i]! - v) * t).toString(16).padStart(2, '0')).join('')}`
}

export interface Band { key: string; label: string; color: string; test: (share: number) => boolean }
export const BANDS: Band[] = [
  { key: 'mostly-against', label: 'Mostly against', color: BOX_COLORS.against, test: (s) => s >= 0.75 },
  { key: 'leaned-against', label: 'Leaned against', color: mix(SPLIT, BOX_COLORS.against, 0.55), test: (s) => s >= 0.6 && s < 0.75 },
  { key: 'split', label: 'Split', color: SPLIT, test: (s) => s > 0.4 && s < 0.6 },
  { key: 'leaned-for', label: 'Leaned for', color: mix(SPLIT, BOX_COLORS.for, 0.55), test: (s) => s > 0.25 && s <= 0.4 },
  { key: 'mostly-for', label: 'Mostly for', color: BOX_COLORS.for, test: (s) => s <= 0.25 },
]

/** The share against among people who took a side, or null when too few did. */
export function shareAgainst(r: Pick<StanceRow, 'speakers_against' | 'speakers_for'> | undefined): number | null {
  if (!r) return null
  const sided = r.speakers_against + r.speakers_for
  return sided >= MIN_SIDED ? r.speakers_against / sided : null
}
export const bandOf = (share: number | null) => (share == null ? null : BANDS.find((b) => b.test(share)) ?? null)

type Topo = { objects: { states: unknown } }
const TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-albers-10m.json'

export default function StanceChoropleth({ rows, unit, subject, href, highlight, quotes }: { rows: StanceRow[]; unit: 'speakers' | 'meetings'; subject: string; href: (code: string) => string; highlight?: string | null; quotes?: Map<string, StateQuote[]> }) {
  const topoQ = useQuery({ queryKey: ['mw', 'topo', 'states'], queryFn: async () => (await (await fetch(TOPO)).json()) as Topo, staleTime: Infinity })
  const [hover, setHover] = useState<string | null>(null)
  const byCode = useMemo(() => new Map(rows.map((r) => [r.state_code, r])), [rows])
  const shapes = useMemo(() => {
    if (!topoQ.data) return []
    const path = geoPath()
    const fc = feature(topoQ.data as never, topoQ.data.objects.states as never) as unknown as { features: Array<{ id: string; properties: { name: string } }> }
    return fc.features.map((f) => ({ code: STATE_FIPS_TO_CODE[String(f.id).padStart(2, '0')] ?? '', d: path(f as never) ?? '' })).filter((s) => s.code)
  }, [topoQ.data])
  const against = rows.reduce((n, r) => n + r.speakers_against, 0)
  const forN = rows.reduce((n, r) => n + r.speakers_for, 0)
  const sided = against + forN
  const pct = sided ? Math.round((against / sided) * 100) : null
  const counts = BANDS.map((b) => ({ b, n: rows.filter((r) => bandOf(shareAgainst(r))?.key === b.key).length }))
  const word = unit === 'speakers' ? 'people' : 'meetings'
  const tip = (code: string) => {
    const r = byCode.get(code)
    const name = STATE_CODE_TO_NAME[code] ?? code
    if (!r || !r.meetings) return `${name}: no meetings on ${subject} yet`
    const s = shareAgainst(r)
    if (s == null) return `${name}: ${r.meetings.toLocaleString('en-US')} meetings; too few ${word} took a side to say (${r.speakers_against} against, ${r.speakers_for} for)`
    return `${name}: ${r.speakers_against} against, ${r.speakers_for} for (${Math.round(s * 100)}% against)`
  }
  const shown = hover ?? highlight ?? null
  // Two real quotes: the shown state's own, else the first one against and the first one for, nationally.
  const all = [...(quotes?.values() ?? [])].flat()
  const picked = (shown && quotes?.get(shown)?.length ? quotes.get(shown)! : [all.find((q) => q.side === 'against'), all.find((q) => q.side === 'for')].filter(Boolean) as StateQuote[]).slice(0, 2)
  return (
    <figure className="m-0 mw-choro">
      {pct != null && (
        <p className="mw-choro-head">
          <span className="mw-display mw-choro-big">{pct}%</span>
          <span>{unit === 'speakers' ? `of the ${sided.toLocaleString('en-US')} people who took a side on ${subject} at a meeting were against.` : `of the ${sided.toLocaleString('en-US')} meetings where the public took a side on ${subject}, it leaned against.`}</span>
        </p>
      )}
      <ul className="mw-choro-key" aria-label="Key">
        {counts.filter((c) => c.n > 0).map(({ b, n }) => (
          <li key={b.key}><span className="mw-choro-swatch" style={{ background: b.color }} aria-hidden="true" />{b.label} <span className="mw-choro-n">{n}</span></li>
        ))}
      </ul>
      {shapes.length ? (
        <svg viewBox="0 0 975 610" width="100%" role="img" aria-label={`Map: in each state, the share of ${word} who took a side on ${subject} that were against`} style={{ display: 'block' }}>
          {shapes.map((s) => {
            const band = bandOf(shareAgainst(byCode.get(s.code)))
            return (
              <a key={s.code} href={href(s.code)} aria-label={tip(s.code)} onMouseEnter={() => setHover(s.code)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(s.code)} onBlur={() => setHover(null)}>
                <path d={s.d} data-box={s.code} fill={band?.color ?? PAPER} stroke={shown === s.code ? '#1c1917' : '#fff'} strokeWidth={shown === s.code ? 2.5 : 1} className="mw-choro-state"><title>{tip(s.code)}</title></path>
              </a>
            )
          })}
        </svg>
      ) : <div className="mw-skel" style={{ minHeight: 320 }} role="status">Drawing the map…</div>}
      <figcaption className="mw-choro-cap">
        {shown ? <strong>{tip(shown)}.</strong> : <>Pick a state to see its places and what was said there.</>}{' '}
        <span>Uncoloured: fewer than {MIN_SIDED} {word} took a side there.</span>
      </figcaption>
      {picked.length > 0 && (
        <div className="mw-choro-quotes">
          {picked.map((q, i) => (
            <blockquote key={i} className="mw-choro-quote">
              {q.side && <span className="mw-choro-side" style={{ color: q.side === 'against' ? BOX_COLORS.against : q.side === 'for' ? BOX_COLORS.for : undefined }}>{q.side === 'against' ? 'Against' : q.side === 'for' ? 'For' : 'Question'}</span>}
              <p className="m-0">“{highlightSnippet(q.text)}”</p>
              <footer className="mw-source">{[q.speakerName, q.role, q.place, humanDate(q.date)].filter(Boolean).join(' · ')}{q.url && <> · <a className="mw-table-link" href={q.url} target="_blank" rel="noreferrer">Watch the moment</a></>}</footer>
            </blockquote>
          ))}
        </div>
      )}
    </figure>
  )
}

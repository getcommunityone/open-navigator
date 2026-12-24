import type { ReadCounts } from '../../api/questionReadings'

interface Props {
  /** Meetings the topic came up in, for the place shown (the home page's count); null when not on record. */
  cameUp: number | null | undefined
  /** The reads' totals for the question and place shown; null while loading. */
  totals: ReadCounts | null | undefined
  /** False under "All questions", where one question's "for" can be another's "against". */
  oneQuestion: boolean
}

const show = (n: number | null | undefined) => (typeof n === 'number' ? n.toLocaleString('en-US') : '—')

function Group({ title, note, rows }: { title: string; note?: string; rows: [string, number | null | undefined][] }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-3" aria-label={title}>
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
      <dl className="mt-1.5 flex flex-wrap gap-x-5 gap-y-2">
        {rows.map(([label, value]) => (
          <div key={label} className="flex flex-col-reverse">
            <dt className="text-xs text-slate-600">{label}</dt>
            <dd className="text-xl font-semibold tabular-nums text-slate-900">{show(value)}</dd>
          </div>
        ))}
      </dl>
      {note ? <p className="mt-1.5 text-[11px] leading-snug text-slate-500">{note}</p> : null}
    </section>
  )
}

/** The chosen question's figures (#5286), all from the responses the map draws from. */
export default function MeetingFigures({ cameUp, totals, oneQuestion }: Props) {
  const t = totals ?? null
  const side = (n: number | undefined) => (t && oneQuestion ? (n ?? 0) : null)
  const silent = t ? Math.max(0, t.meetings_read - t.public_for - t.public_against - t.public_both) : undefined
  return (
    <div className="grid gap-2 lg:grid-cols-[1fr_2fr_1fr]">
      <Group title="Meetings" rows={[['came up', cameUp], ['read', t?.meetings_read]]} />
      <Group
        title="Public comments (meetings)"
        note={oneQuestion ? undefined : 'Pick one question to see for and against.'}
        rows={[
          ['spoke for', side(t?.public_for)],
          ['spoke against', side(t?.public_against)],
          ['spoke both ways', side(t?.public_both)],
          ['no side taken', side(silent)],
        ]}
      />
      <Group title="Votes on agenda items" note="Across the whole topic, not one question." rows={[['passed', t?.votes_passed], ['failed', t?.votes_failed]]} />
    </div>
  )
}

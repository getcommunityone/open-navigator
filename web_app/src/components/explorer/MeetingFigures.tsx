import type { ReadCounts } from '../../api/questionReadings'
import { OPENPUBLICA_NOTE } from '../home/questionReads'
import { InfoHelpTrigger } from '../InfoHelpTrigger'
import type { MeasureId } from '../../utils/meetingMeasures'

interface Props {
  /** The state or county the figures are for; empty for the whole country. */
  where?: string
  /** The topic in plain words, for what the comment figures cover. */
  subject?: string
  /** Meetings the topic came up in, for the place shown (the home page's count); null when not on record. */
  cameUp: number | null | undefined
  /** The reads' totals for the question and place shown; null while loading. */
  totals: ReadCounts | null | undefined
  /** The measure the map is coloured by. */
  measure: MeasureId
  onMeasure: (m: MeasureId) => void
}

type Row = [MeasureId, string, number | null | undefined]

const show = (n: number | null | undefined) => (typeof n === 'number' ? n.toLocaleString('en-US') : '—')

function Group({ title, note, help, rows, measure, onMeasure }: { title: string; note?: string; /** The full account of the figures, behind the title's ⓘ. */ help?: string; rows: Row[] } & Pick<Props, 'measure' | 'onMeasure'>) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-3" aria-label={title}>
      <div className="flex items-start justify-between gap-2">
        <h3 className="px-1 !font-sans text-[15px] font-semibold text-slate-900">{title}</h3>
        {help ? <InfoHelpTrigger topic={title} align="right" help={help} /> : null}
      </div>
      <div className="mt-1 flex flex-wrap gap-1">
        {rows.map(([id, label, value]) => (
          <button
            key={id}
            type="button"
            data-measure={id}
            aria-pressed={id === measure}
            onClick={() => onMeasure(id)}
            className={`rounded-md border px-2 py-1 text-left ${id === measure ? 'border-teal-700 bg-teal-50' : 'border-transparent hover:bg-slate-100'}`}
          >
            <span className="block text-xl font-semibold tabular-nums text-slate-900">{show(value)}</span>
            <span className="block text-[13px] text-slate-700">{label}</span>
          </button>
        ))}
      </div>
      {note ? <p className="mt-1 px-1 text-[13px] leading-snug text-slate-600">{note}</p> : null}
    </section>
  )
}

/** The chosen question's figures (#5286), in meetings; each one colours the map. */
export default function MeetingFigures({ where, subject = 'this topic', cameUp, totals, measure, onMeasure }: Props) {
  const t = totals ?? null
  const silent = t ? Math.max(0, t.meetings_read - t.public_for - t.public_against - t.public_both) : null
  const g = { measure, onMeasure }
  return (
    <div className="flex flex-col gap-2">
      <Group {...g} title={where ? `Meetings in ${where}` : 'Meetings'} note="Every meeting where the words came up, even once." rows={[['came_up', 'mentioned it', cameUp]]} />
      <Group
        {...g}
        title="Public comments (meetings)"
        // What we read, and that AI read some of it, stays in view; the rest is one press away (#5774).
        note={t ? `From the ${show(t.meetings_read)} meetings we've read on ${subject} so far.${t.includes_openpublica ? ' AI read some of them from summaries.' : ''}` : undefined}
        help={t ? `"No side taken" includes meetings where this question did not come up.${t.includes_openpublica ? ` ${OPENPUBLICA_NOTE}` : ''}` : undefined}
        rows={[
          ['for', 'spoke for', t?.public_for],
          ['against', 'spoke against', t?.public_against],
          ['both', 'spoke both ways', t?.public_both],
          ['none', 'no side taken', silent],
        ]}
      />
      <Group
        {...g}
        title="Votes on agenda items"
        note="Across the whole topic, not one question."
        rows={[
          ['passed', 'passed', t?.votes_passed],
          ['failed', 'failed', t?.votes_failed],
        ]}
      />
    </div>
  )
}

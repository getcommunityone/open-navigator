// How many meetings had speakers on one side only, or on both (#5567), a row a question. The counts are the question
// readings' own: the ones the Maps page prints for the same question and place.
import type { TopicQuestionReadings } from '../../api/questionReadings'
import { count, SHARE_FLOOR, sideRows, sidesLegend, sidesTitle, BOTH_COLOR, type SideRow } from './sayWords'
import { fmt } from '../../utils/stanceGame'
import ChartFrame from '../chart/ChartFrame'
import HowCalculated from '../stance/HowCalculated'
import { OPENPUBLICA_NOTE } from '../home/questionReads'

function Row({ r }: { r: SideRow }) {
  const parts = [
    { key: 'for', n: r.onlyFor, color: r.forColor, label: r.forLabel },
    { key: 'both', n: r.both, color: BOTH_COLOR, label: 'Both sides' },
    { key: 'against', n: r.onlyAgainst, color: r.againstColor, label: r.againstLabel },
  ]
  return (
    <li className="py-3" data-testid="wps-side-row">
      <p className="m-0 text-sm font-semibold leading-snug text-stone-900">{r.question}</p>
      {/* Too few meetings for a share: the counts alone, never a full-width bar. */}
      {r.sided >= SHARE_FLOOR && (
        <div className="mt-1.5 flex h-4 gap-0.5 overflow-hidden rounded-full" aria-hidden="true" data-testid="wps-side-bar">
          {parts.filter((p) => p.n > 0).map((p) => <span key={p.key} className="block h-full" style={{ flex: `${p.n} 0 3px`, background: p.color }} />)}
        </div>
      )}
      <ul className="m-0 mt-1.5 flex list-none flex-wrap gap-x-4 gap-y-0.5 p-0 text-[13px] text-stone-700">
        {parts.map((p) => (
          <li key={p.key} className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 flex-none rounded-sm" style={{ background: p.color }} aria-hidden="true" />
            <span><strong className="tabular-nums text-stone-900">{fmt(p.n)}</strong> {p.label}</span>
          </li>
        ))}
      </ul>
    </li>
  )
}

export default function SaySides({ d, subject, topIsYear = null }: { d: TopicQuestionReadings; subject: string; /** The year the line at the top of the page counts, when that line isn't these meetings. */ topIsYear?: string | null }) {
  const rows = sideRows(d)
  const read = d.totals?.meetings_read ?? 0
  if (rows.length === 0) {
    return <p className="m-0 mt-2 text-sm text-stone-700" data-testid="wps-sides-none">{read > 0 ? `No public speaker took a side in the ${count(read, 'meeting')} we’ve read on ${subject} here.` : `We haven’t read a meeting on ${subject} here yet.`}</p>
  }
  return (
    <ChartFrame
      className="mt-2"
      title={<>{sidesTitle(rows)}{' '}<HowCalculated caption={{ basis: `Each number is meetings, not people. A meeting counts as one side when every public speaker who took a side on that question took the same one. A public speaker is anyone who isn’t an official or staff: mostly residents, and sometimes the applicant. AI read the meetings, and it makes mistakes. A meeting can count on more than one question.${rows.some((r) => r.sided < SHARE_FLOOR) ? ` A question with fewer than ${SHARE_FLOOR} meetings has no bar.` : ''}${d.totals?.includes_openpublica ? ` ${OPENPUBLICA_NOTE}` : ''}` }} /></>}
      titleAs="h3"
      titleClassName="!font-sans !text-[15px]"
      legend={sidesLegend(rows)}
      legendFirst
      legendClassName="!text-[13px]"
    >
      <ul className="m-0 mt-1 list-none divide-y divide-stone-200 p-0">{rows.map((r) => <Row key={r.slug} r={r} />)}</ul>
      <p className="m-0 mt-1 text-[13px] leading-snug text-stone-600">
        From the {count(read, 'meeting')} we’ve read on {subject}. These are meetings, not speakers. The people who come to a meeting aren’t the whole town, so this isn’t a poll.
        {topIsYear && ` They are from every year${d.totals?.includes_openpublica ? ', and some were read by Open Publica' : ''}. The line at the top of the page is ${topIsYear} only, from the captions of our own recordings, so its count of meetings is different.`}
      </p>
    </ChartFrame>
  )
}

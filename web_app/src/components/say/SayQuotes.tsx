// What public speakers said, by question, both sides side by side (#5567). No speaker is named. Each quote opens our meeting page
// at its second, says its side in the question's own words, and has its own "Report a mistake".
import { useState } from 'react'
import type { QuestionQuotes, TopicQuote } from '../../api/meetingQuotes'
import { useIsMobile } from '../../hooks/useMediaQuery'
import { fmt } from '../../utils/stanceGame'
import { QuoteLink, quotePlace } from '../home/HomeQuotes'
import ReportMistake from '../ReportMistake'
import { MORE } from './SayMeetings'
import { asQuestion, count } from './sayWords'

/** Quotes a side at first: fewer on a phone, where the sides are one under the other. */
const FIRST = 3
const FIRST_PHONE = 2

function Side({ label, total, quotes, first }: { label: string; total: number; quotes: TopicQuote[]; first: number }) {
  return (
    <section className="min-w-0" data-testid="wps-side">
      <h4 className="m-0 !font-sans text-sm font-bold text-stone-900">
        {label} <span className="font-normal text-stone-600">· {total > 0 ? count(total, 'quote') : 'no quotes'}</span>
      </h4>
      {quotes.length === 0 ? (
        <p className="m-0 mt-2 rounded-xl border border-dashed border-stone-300 p-3 text-sm text-stone-700">We only have quotes from the other side of this question here.</p>
      ) : (
        <ul className="m-0 mt-1 list-none space-y-2 p-0">
          {quotes.slice(0, first).map((q) => (
            <li key={q.meeting_reading_side_id} className="rounded-xl border border-stone-200" data-testid="wps-quote">
              <QuoteLink q={q} testId="wps-quote" showPlay />
              <ReportMistake about={{ recordType: 'transcript', recordId: q.meeting_reading_side_id, stateCode: q.state_code, place: quotePlace(q), quote: true }} className="px-3 pb-1" />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Question({ q, onMore }: { q: QuestionQuotes; onMore: () => void }) {
  const [all, setAll] = useState(false)
  const least = useIsMobile() ? FIRST_PHONE : FIRST
  const first = all ? Infinity : least
  const forQ = q.for_quotes ?? []
  const againstQ = q.against_quotes ?? []
  const forN = q.for_total ?? 0
  const againstN = q.against_total ?? 0
  const loadedAll = forQ.length >= forN && againstQ.length >= againstN
  return (
    <li className="py-5 first:pt-3" data-testid="wps-question">
      <h3 className="m-0 !font-sans text-base font-bold leading-snug text-teal-900">{asQuestion(q.label)}</h3>
      <div className="mt-3 grid gap-x-5 gap-y-4 min-[700px]:grid-cols-2">
        <Side label={q.for_label} total={forN} quotes={forQ} first={first} />
        <Side label={q.against_label} total={againstN} quotes={againstQ} first={first} />
      </div>
      {!all && Math.max(forN, againstN) > least && (
        <button type="button" className={`mt-3 ${MORE}`} onClick={() => { setAll(true); if (!loadedAll) onMore() }}>
          Show more quotes
          <span className="sr-only"> on “{asQuestion(q.label)}”</span>
        </button>
      )}
      {all && !loadedAll && <p className="m-0 mt-2 text-[13px] text-stone-600">These are the newest, at most {fmt(Math.max(forQ.length, againstQ.length))} a side.</p>}
    </li>
  )
}

export default function SayQuotes({ questions, onMore }: { questions: QuestionQuotes[]; onMore: () => void }) {
  return <ul className="m-0 list-none divide-y divide-stone-200 p-0">{questions.map((q) => <Question key={q.proposition_slug} q={q} onMore={onMore} />)}</ul>
}

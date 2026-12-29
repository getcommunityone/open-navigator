import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { FlagIcon } from '@heroicons/react/24/outline'
import { postReport, reportedPage, type ReportedChat, type ReportKind, type ReportRecordType } from '../api/reports'
import { track } from '../lib/analytics'

/**
 * "Report a mistake" (#4284): a small button beside a summary, transcript, decision or chat answer, and in the footer of
 * every page. It opens a short form in place. No sign-in, no email: the report goes to our review list and nowhere else.
 * It says "saved" only once the server has kept it. Design: web_docs/docs/development/reader-reports.md.
 */
export interface MistakeAbout {
  recordType: ReportRecordType
  /** Which record; left out for a page or a chat answer. */
  recordId?: string | null
  stateCode?: string | null
  place?: string | null
  /** The question and answer, for a chat answer only: it is kept nowhere else. */
  chat?: ReportedChat
  /** One quote from a transcript (#5567): the form asks about the quote. It is still kept as a transcript report. */
  quote?: boolean
}

const PRIVACY: [ReportKind, string] = ['privacy', 'It shows something private']
const OTHER: [ReportKind, string] = ['other', 'Something else']

/** What can be wrong, in plain words, for each kind of record. */
export const REPORT_CHOICES: Record<ReportRecordType, [ReportKind, string][]> = {
  meeting_summary: [
    ['wrong_fact', 'A fact is wrong'],
    ['missing', 'It leaves out something important'],
    ['wrong_person', 'The wrong person is named'],
    ['wrong_place', 'It’s the wrong place or meeting'],
    PRIVACY,
    OTHER,
  ],
  transcript: [
    ['wrong_fact', 'The words are wrong'],
    ['wrong_person', 'The wrong speaker is shown'],
    ['missing', 'Part of it is missing'],
    ['wrong_place', 'It’s from another meeting'],
    PRIVACY,
    OTHER,
  ],
  decision: [
    ['wrong_fact', 'The decision or the vote is wrong'],
    ['missing', 'It leaves out something important'],
    ['wrong_person', 'The wrong person is named'],
    ['wrong_place', 'It’s the wrong place or meeting'],
    PRIVACY,
    OTHER,
  ],
  meeting: [
    ['wrong_fact', 'A fact is wrong'],
    ['wrong_date', 'The date is wrong'],
    ['wrong_place', 'It’s the wrong place'],
    ['missing', 'Something is missing'],
    PRIVACY,
    OTHER,
  ],
  chat_answer: [
    ['wrong_fact', 'The answer is wrong'],
    ['not_in_sources', 'The sources don’t say this'],
    ['missing', 'It missed something'],
    ['wrong_place', 'It’s about the wrong place'],
    PRIVACY,
    OTHER,
  ],
  page: [
    ['wrong_fact', 'A number or fact is wrong'],
    ['out_of_date', 'It’s out of date'],
    ['missing', 'Something is missing'],
    ['wrong_place', 'It’s about the wrong place'],
    PRIVACY,
    OTHER,
  ],
}

/** What can be wrong with one quote. No speaker is named beside it, and AI sorted it by side, so it can be on the wrong one. */
export const QUOTE_CHOICES: [ReportKind, string][] = [
  ['not_in_sources', 'The speaker wasn’t on this side'],
  ['wrong_fact', 'The words are wrong'],
  ['wrong_place', 'It’s from another meeting'],
  PRIVACY,
  OTHER,
]

const ABOUT: Record<ReportRecordType, string> = {
  meeting_summary: 'this summary',
  transcript: 'this transcript',
  decision: 'this decision',
  meeting: 'this meeting',
  chat_answer: 'this answer',
  page: 'this page',
}

const aboutWords = (about: MistakeAbout): string => (about.quote ? 'this quote' : ABOUT[about.recordType])

/** Sends one report; true only once the server says it is kept. A failure is the caller's to show, never thrown. */
export async function sendReport(about: MistakeAbout, kind: ReportKind, note: string, page: { pathname: string; search: string }): Promise<boolean> {
  const stateCode = (about.stateCode ?? '').toUpperCase()
  try {
    const stored = await postReport({
      record_type: about.recordType,
      record_id: about.recordId ?? null,
      kind,
      page_path: reportedPage(page),
      state_code: /^[A-Z]{2}$/.test(stateCode) ? stateCode : null,
      place: about.place?.slice(0, 120) || null,
      note: note.trim() || null,
      chat: about.chat ?? null,
    })
    // Only once it is kept, and only the kind of record and mistake: never the words or which record.
    if (stored) track('report_mistake', { record_type: about.recordType, content_type: kind })
    return stored
  } catch {
    return false
  }
}

const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700'

export function ReportForm({ about, onClose, onSaved, startKind = null }: { about: MistakeAbout; onClose: () => void; onSaved: () => void; startKind?: ReportKind | null }) {
  const id = useId()
  const [kind, setKind] = useState<ReportKind | null>(startKind)
  const [note, setNote] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'failed'>('idle')
  const first = useRef<HTMLInputElement>(null)
  useEffect(() => first.current?.focus(), [])

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!kind || state === 'sending') return
    setState('sending')
    if (await sendReport(about, kind, note, window.location)) onSaved()
    else setState('failed')
  }

  return (
    <form
      onSubmit={(e) => void submit(e)}
      onKeyDown={(e) => {
        if (e.key !== 'Escape') return
        e.stopPropagation() // Escape also closes some whole pages (About, the chat): here it closes only this form.
        onClose()
      }}
      className="mt-2 w-full max-w-md rounded-lg border border-gray-300 bg-white p-4 text-left text-sm text-gray-800"
      data-testid="report-form"
    >
      <fieldset>
        <legend className="font-semibold text-gray-900">What is wrong with {aboutWords(about)}?</legend>
        <div className="mt-1">
          {(about.quote ? QUOTE_CHOICES : REPORT_CHOICES[about.recordType]).map(([value, label], i) => (
            <label key={value} className="flex min-h-[44px] cursor-pointer items-center gap-2.5 sm:min-h-[32px]">
              <input
                ref={i === 0 ? first : undefined}
                type="radio"
                name={`${id}-kind`}
                value={value}
                required
                checked={kind === value}
                onChange={() => setKind(value)}
                className="h-4 w-4 shrink-0 accent-teal-700"
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      {kind === 'privacy' && (
        <p className="mt-2 text-gray-700">
          To ask us to correct, hide or remove how you’re shown, see{' '}
          <Link to="/corrections" className="font-medium text-teal-800 underline">
            Corrections and removals
          </Link>
          .
        </p>
      )}
      <label className="mt-2 block font-semibold text-gray-900">
        {kind === 'other' ? 'What is wrong?' : 'What should it say? (optional)'}
        <textarea
          rows={3}
          maxLength={2000}
          required={kind === 'other'}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className={`mt-1 block w-full rounded-md border border-gray-400 p-2 text-base font-normal text-gray-900 sm:text-sm ${FOCUS}`}
        />
      </label>
      <p className="mt-2 text-xs text-gray-600">
        {about.chat ? 'We keep your question and this answer with the report. ' : ''}
        We don’t keep who you are. Please leave out private details; we remove email addresses and phone numbers.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={state === 'sending'}
          className={`min-h-[44px] rounded-lg bg-teal-700 px-4 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 ${FOCUS}`}
        >
          {state === 'sending' ? 'Sending…' : 'Send report'}
        </button>
        <button type="button" onClick={onClose} className={`min-h-[44px] rounded-lg px-4 text-sm font-medium text-gray-700 hover:bg-gray-100 ${FOCUS}`}>
          Cancel
        </button>
      </div>
      {state === 'failed' && (
        <p className="mt-2 text-red-800" role="alert">
          Your report wasn’t saved. Please try again.
        </p>
      )}
    </form>
  )
}

/** One per record: moving to another record starts again, so "saved" never stays on a record nobody reported. */
export default function ReportMistake(props: { about: MistakeAbout; className?: string }) {
  return <Report key={`${props.about.recordType}:${props.about.recordId ?? ''}`} {...props} />
}

function Report({ about, className = '' }: { about: MistakeAbout; className?: string }) {
  const [view, setView] = useState<'closed' | 'open' | 'saved'>('closed')
  const button = useRef<HTMLButtonElement>(null)
  const thanks = useRef<HTMLParagraphElement>(null)
  // The form is gone, so a keyboard or screen reader user lands on the answer instead of the top of the page.
  useEffect(() => {
    if (view === 'saved') thanks.current?.focus()
  }, [view])
  if (view === 'saved') {
    return (
      <p ref={thanks} tabIndex={-1} className={`py-2 text-sm text-gray-700 ${className}`} role="status">
        Thank you. Your report is saved for review.
      </p>
    )
  }
  return (
    <div className={className} data-testid="report-mistake" data-report-type={about.recordType}>
      <button
        ref={button}
        type="button"
        aria-expanded={view === 'open'}
        onClick={() => setView(view === 'open' ? 'closed' : 'open')}
        className={`inline-flex min-h-[44px] items-center gap-1.5 rounded text-[13px] font-medium text-gray-600 underline-offset-2 hover:text-gray-900 hover:underline sm:min-h-[32px] ${FOCUS}`}
      >
        <FlagIcon className="h-4 w-4" aria-hidden="true" />
        Report a mistake
        {about.recordType !== 'page' && <span className="sr-only"> in {aboutWords(about)}</span>}
      </button>
      {view === 'open' && (
        <ReportForm
          about={about}
          onSaved={() => setView('saved')}
          onClose={() => {
            setView('closed')
            button.current?.focus()
          }}
        />
      )}
    </div>
  )
}

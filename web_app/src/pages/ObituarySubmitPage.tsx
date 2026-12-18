// #3243: a free form for families (and funeral homes without an API) to submit a death notice. It goes to
// `POST /api/obituaries/submit`, which redacts the text and saves it as `pending_review`: nothing is published until a
// moderator approves it. The email is for verification and removal only, kept private and cleared after 90 days.
import { useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { withSpan } from '../instrumentation'
import {
  EMPTY_FORM,
  MAX_TEXT,
  RIGHTS_TEXT,
  buildObituaryPayload,
  submitErrorMessage,
  submitObituary,
  type ObituaryForm,
} from '../api/obituarySubmit'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'

type Status = { kind: 'idle' } | { kind: 'sending' } | { kind: 'sent' } | { kind: 'error'; message: string }
type Errors = Partial<Record<keyof ObituaryForm, string>>

/** The plain-words privacy note: what we change before a notice is shown, and what we can't undo. */
export function PrivacyNote() {
  return (
    <div className="rounded-lg border border-gray-200 bg-gray-50 p-4 text-sm text-gray-700" data-obit-privacy="">
      <p className="font-semibold text-gray-900">Before you write</p>
      <ul className="mt-1 list-disc space-y-1 pl-5">
        <li>The person who died is named in full. We shorten the names of living people to a first name and an initial.</li>
        <li>We leave out children&apos;s and grandchildren&apos;s names (we say how many instead), home addresses, and health details.</li>
        <li>A moderator reads every notice before it is published. We may edit it to follow these rules.</li>
        <li>
          Published notices are free for others to copy under the license you choose. You can ask us to take a notice
          down at any time, but copies others have already taken can&apos;t be recalled.
        </li>
        <li>Your email is used only to check the notice and to handle a removal request. It is never shown, and we delete it after 90 days.</li>
      </ul>
    </div>
  )
}

function Field({ label, error, children, hint }: { label: string; error?: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block text-sm">
      <span className="font-medium text-gray-900">{label}</span>
      {hint && <span className="block text-xs text-gray-500">{hint}</span>}
      <span className="mt-1 block">{children}</span>
      {error && (
        <span className="mt-1 block text-xs text-red-700" role="alert">
          {error}
        </span>
      )}
    </label>
  )
}

const input = 'w-full rounded border border-gray-300 px-3 py-2'

export interface ObituaryFormViewProps {
  form: ObituaryForm
  errors: Errors
  status: Status
  onChange: (name: keyof ObituaryForm, value: string | boolean) => void
  onSubmit: (e: FormEvent) => void
}

export function ObituaryFormView({ form, errors, status, onChange, onSubmit }: ObituaryFormViewProps) {
  if (status.kind === 'sent') {
    return (
      <div className="card space-y-2" role="status" data-obit-sent="">
        <h2 className="text-lg font-semibold text-gray-900">Thank you. The notice is waiting for review.</h2>
        <p className="text-sm text-gray-700">
          A moderator will read it before it is published. Nothing is public until then.
        </p>
      </div>
    )
  }
  const text = (name: keyof ObituaryForm) => ({
    name,
    value: form[name] as string,
    onChange: (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => onChange(name, e.target.value),
  })
  return (
    <form className="space-y-4" onSubmit={onSubmit} noValidate data-obit-form="">
      <PrivacyNote />
      <Field label="Full name of the person who died" error={errors.full_name}>
        <input className={input} type="text" maxLength={200} required {...text('full_name')} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Date of birth (optional)" error={errors.birth_date}>
          <input className={input} type="date" {...text('birth_date')} />
        </Field>
        <Field label="Date of death" error={errors.death_date}>
          <input className={input} type="date" required {...text('death_date')} />
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Town or city (optional)">
          <input className={input} type="text" maxLength={120} {...text('city')} />
        </Field>
        <Field label="State (optional)" error={errors.state_code}>
          <select className={input} {...text('state_code')}>
            <option value="">Choose a state</option>
            {Object.entries(STATE_CODE_TO_NAME)
              .sort((a, b) => a[1].localeCompare(b[1]))
              .map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
          </select>
        </Field>
      </div>
      <Field label="The notice" error={errors.obituary_text} hint={`Up to ${MAX_TEXT.toLocaleString()} characters.`}>
        <textarea className={input} rows={10} maxLength={MAX_TEXT} required {...text('obituary_text')} />
      </Field>
      <fieldset className="space-y-3 rounded-lg border border-gray-200 p-4">
        <legend className="px-1 text-sm font-medium text-gray-900">Service details (optional)</legend>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Date">
            <input className={input} type="date" {...text('service_date')} />
          </Field>
          <Field label="Time">
            <input className={input} type="text" maxLength={40} {...text('service_time')} />
          </Field>
        </div>
        <Field label="Place">
          <input className={input} type="text" maxLength={200} {...text('service_location_name')} />
        </Field>
        <Field label="Address of the service">
          <input className={input} type="text" maxLength={300} {...text('service_address')} />
        </Field>
        <Field label="Livestream link" error={errors.service_livestream_url}>
          <input className={input} type="url" maxLength={500} {...text('service_livestream_url')} />
        </Field>
      </fieldset>
      <fieldset className="space-y-2" data-obit-license="">
        <legend className="text-sm font-medium text-gray-900">License</legend>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="radio"
            name="license_type"
            value="CC-BY-4.0"
            checked={form.license_type === 'CC-BY-4.0'}
            onChange={() => onChange('license_type', 'CC-BY-4.0')}
          />
          <span>CC BY 4.0: anyone may share it, with credit (the default).</span>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="radio"
            name="license_type"
            value="CC0"
            checked={form.license_type === 'CC0'}
            onChange={() => onChange('license_type', 'CC0')}
          />
          <span>CC0: anyone may share it, no credit needed.</span>
        </label>
      </fieldset>
      <Field label="Your email" error={errors.submitter_email} hint="To check the notice with you and to handle a removal request. Never shown.">
        <input className={input} type="email" maxLength={254} required autoComplete="email" {...text('submitter_email')} />
      </Field>
      {/* Honeypot: hidden from people and screen readers; a bot that fills it is dropped by the API. */}
      <div aria-hidden="true" style={{ position: 'absolute', left: '-10000px', width: 1, height: 1, overflow: 'hidden' }}>
        <label>
          Website
          <input type="text" tabIndex={-1} autoComplete="off" {...text('website')} />
        </label>
      </div>
      <div>
        <label className="flex items-start gap-2 text-sm text-gray-900" data-obit-rights="">
          <input
            type="checkbox"
            name="rights_confirmed"
            checked={form.rights_confirmed}
            onChange={(e) => onChange('rights_confirmed', e.target.checked)}
            required
          />
          <span>{RIGHTS_TEXT}</span>
        </label>
        {errors.rights_confirmed && (
          <span className="mt-1 block text-xs text-red-700" role="alert">
            {errors.rights_confirmed}
          </span>
        )}
      </div>
      {status.kind === 'error' && (
        <p className="text-sm text-red-700" role="alert" data-obit-error="">
          {status.message}
        </p>
      )}
      <button type="submit" className="btn-primary" disabled={status.kind === 'sending'}>
        {status.kind === 'sending' ? 'Sending…' : 'Send for review'}
      </button>
    </form>
  )
}

/**
 * #4255: no page shows a published notice yet (#3244), so a family is told that instead of being asked to write one nobody
 * could read. Set it to true in the change that adds the page. The form, its API and the review queue are unchanged.
 */
export const NOTICES_CAN_BE_READ: boolean = false

export function NoticesNotOpen() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-8" data-testid="obituaries-not-open">
      <h1 className="mb-2 text-2xl font-bold text-gray-900">Death notices aren&apos;t open yet</h1>
      <p className="text-gray-700">
        We don&apos;t have a page that shows them yet, so we aren&apos;t taking notices. When it is ready, families and funeral homes can
        send one here, free.
      </p>
      <p className="mt-4">
        <Link to="/your-town" className="font-semibold text-teal-800 underline">
          Go to your town
        </Link>
      </p>
    </div>
  )
}

export default function ObituarySubmitPage() {
  return NOTICES_CAN_BE_READ ? <ObituarySubmitForm /> : <NoticesNotOpen />
}

function ObituarySubmitForm() {
  const [form, setForm] = useState<ObituaryForm>(EMPTY_FORM)
  const [errors, setErrors] = useState<Errors>({})
  const [status, setStatus] = useState<Status>({ kind: 'idle' })

  const onChange = (name: keyof ObituaryForm, value: string | boolean) => setForm((f) => ({ ...f, [name]: value }))

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const built = buildObituaryPayload(form)
    if (!built.ok) {
      setErrors(built.errors)
      return
    }
    setErrors({})
    setStatus({ kind: 'sending' })
    try {
      // The span carries no field of the form: no name, text or email (AGENTS.md, "Our users' data").
      await withSpan('obituary.submit', () => submitObituary(built.payload))
      setStatus({ kind: 'sent' })
    } catch (err) {
      const code = (err as { response?: { status?: number } })?.response?.status
      setStatus({ kind: 'error', message: submitErrorMessage(code) })
    }
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <h1 className="mb-2 text-2xl font-bold text-gray-900">Submit a death notice</h1>
      <p className="mb-6 text-sm text-gray-700">
        Free for families and funeral homes. Every notice is reviewed by a person before it is published.
      </p>
      <ObituaryFormView form={form} errors={errors} status={status} onChange={onChange} onSubmit={onSubmit} />
    </div>
  )
}

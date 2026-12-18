import { useOfferedProviders } from '../../hooks/useOfferedProviders'
import { useId, useState } from 'react'
import { useOptionalAuth } from '../../contexts/AuthContext'
import { contactMailto } from '../../utils/contact'
import {
  EMPTY_SPEAKER_CLAIM_FORM,
  SPEAKER_CLAIM_ACTIONS,
  SPEAKER_CLAIM_LIMITS,
  fieldsFor,
  speakerClaimError,
  speakerClaimProblem,
  submitSpeakerClaim,
  type SpeakerClaimForm,
} from '../../lib/speakerClaim'

const SIGN_IN_PROVIDERS: readonly { id: string; label: string }[] = [
  { id: 'google', label: 'Google' },
  { id: 'facebook', label: 'Facebook' },
  { id: 'github', label: 'GitHub' },
]

/**
 * "Is this you?" under a quoted public comment (#1064). The quote is the way in: we never look a resident up or
 * contact them. A signed-in reader asks to claim, correct, hide or remove the quote, or sends feedback; the request is
 * stored pending and a moderator decides. A reader who isn't signed in can hide their name or remove the quote by email,
 * with no sign-in or proof; showing or correcting a full name needs sign-in, so only the speaker can change it.
 */
export default function IsThisYou({ commentId, initialPhase = 'closed' }: { commentId: string; initialPhase?: 'closed' | 'open' }) {
  // #4086: only the sign-in methods set up on this site.
  const offeredProviders = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const auth = useOptionalAuth()
  const [phase, setPhase] = useState<'closed' | 'open' | 'sent'>(initialPhase)

  if (phase === 'closed') {
    return (
      <button type="button" className="folio-link-btn is-this-you-btn" aria-expanded={false} onClick={() => setPhase('open')}>
        Is this you?
      </button>
    )
  }

  if (phase === 'sent') {
    return (
      <p className="is-this-you-panel text-sm text-gray-700" role="status" data-testid="is-this-you-sent">
        Thank you. A moderator will check your request against the recording. Nothing changes on the site until then.
      </p>
    )
  }

  const close = (
    <button type="button" className="folio-link-btn" onClick={() => setPhase('closed')}>
      Close
    </button>
  )

  if (!auth?.isAuthenticated) {
    // login() only returns to a full URL on this site's origin, so the reader comes back to this quote's page.
    const returnTo =
      typeof window !== 'undefined' ? window.location.origin + window.location.pathname + window.location.search : undefined
    return (
      <div className="is-this-you-panel mt-2 rounded-lg border border-gray-200 bg-white p-3 text-sm" data-testid="is-this-you-signin">
        <p className="text-gray-700">
          If you said this, you can hide your name or remove the quote without signing in. To show your full name or
          correct it, sign in so only you can change it. We don't look you up or contact you.
        </p>
        <p className="mt-2">
          <a
            className="folio-link-btn"
            data-testid="is-this-you-email"
            href={contactMailto(
              'Hide my name or remove a quote',
              `Quote: ${commentId}\nPage: ${returnTo ?? ''}\nWhat I'd like: hide my name / remove the quote`,
            )}
          >
            Hide my name or remove this quote: email us
          </a>
        </p>
        {auth ? (
          <p className="mt-2 flex flex-wrap gap-2">
            {offeredProviders.map((p) => (
              <button key={p.id} type="button" className="folio-link-btn" onClick={() => auth.login(p.id, returnTo)}>
                Sign in with {p.label}
              </button>
            ))}
          </p>
        ) : null}
        <p className="mt-2">{close}</p>
      </div>
    )
  }

  return <SpeakerClaimRequestForm commentId={commentId} onSent={() => setPhase('sent')} onClose={() => setPhase('closed')} />
}

/** The signed-in reader's request form. Says what is missing before it sends; a moderator decides every request. */
export function SpeakerClaimRequestForm({
  commentId,
  onSent,
  onClose,
  initialForm = EMPTY_SPEAKER_CLAIM_FORM,
}: {
  commentId: string
  onSent: () => void
  onClose: () => void
  initialForm?: SpeakerClaimForm
}) {
  const [phase, setPhase] = useState<'open' | 'sending'>('open')
  const [form, setForm] = useState<SpeakerClaimForm>(initialForm)
  const [error, setError] = useState<string | null>(null)
  const id = useId()
  const set = (patch: Partial<SpeakerClaimForm>) => {
    setForm((f) => ({ ...f, ...patch }))
    setError(null)
  }
  const fields = fieldsFor(form.action)
  const problem = speakerClaimProblem(form)
  const send = async () => {
    if (problem) {
      setError(problem)
      return
    }
    setPhase('sending')
    try {
      await submitSpeakerClaim(commentId, form)
      onSent()
    } catch (err) {
      setError(speakerClaimError(err))
      setPhase('open')
    }
  }

  return (
    <form
      className="is-this-you-panel mt-2 space-y-3 rounded-lg border border-gray-200 bg-white p-3 text-sm"
      data-testid="is-this-you-form"
      onSubmit={(e) => {
        e.preventDefault()
        void send()
      }}
    >
      <fieldset>
        <legend className="font-semibold text-gray-900">What would you like us to do?</legend>
        {SPEAKER_CLAIM_ACTIONS.map((a) => (
          <label key={a.action} className="mt-1 flex items-start gap-2">
            <input
              type="radio"
              name={`${id}-action`}
              value={a.action}
              checked={form.action === a.action}
              onChange={() => set({ action: a.action })}
            />
            <span>
              {a.label}
              <span className="block text-xs text-gray-500">{a.help}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {fields.verify ? (
        <>
          <label className="flex items-start gap-2">
            <input type="checkbox" checked={form.confirmsMeeting} onChange={(e) => set({ confirmsMeeting: e.target.checked })} />
            <span>I spoke at this meeting.</span>
          </label>
          <label className="block">
            <span className="text-gray-900">The gist of what you said</span>
            <textarea
              className="mt-1 w-full rounded border border-gray-300 p-2"
              rows={2}
              maxLength={SPEAKER_CLAIM_LIMITS.gist}
              value={form.gist}
              onChange={(e) => set({ gist: e.target.value })}
            />
          </label>
        </>
      ) : null}
      {fields.name ? (
        <label className="block">
          <span className="text-gray-900">{form.action === 'claim' ? 'Full name or organization to show' : 'The right name (optional)'}</span>
          <input
            type="text"
            className="mt-1 w-full rounded border border-gray-300 p-2"
            maxLength={SPEAKER_CLAIM_LIMITS.displayName}
            value={form.displayName}
            onChange={(e) => set({ displayName: e.target.value })}
          />
        </label>
      ) : null}
      <label className="block">
        <span className="text-gray-900">{form.action === 'feedback' ? 'Your feedback' : 'Anything else (optional)'}</span>
        <textarea
          className="mt-1 w-full rounded border border-gray-300 p-2"
          rows={2}
          maxLength={SPEAKER_CLAIM_LIMITS.note}
          value={form.note}
          onChange={(e) => set({ note: e.target.value })}
        />
      </label>
      {error ? (
        <p className="text-red-700" role="alert">
          {error}
        </p>
      ) : null}
      <p className="text-xs text-gray-500">
        A moderator checks every request. We keep only what you write here, and you can delete your request.
      </p>
      <p className="flex gap-3">
        <button type="submit" className="folio-link-btn" disabled={phase === 'sending'}>
          {phase === 'sending' ? 'Sending…' : 'Send request'}
        </button>
        <button type="button" className="folio-link-btn" onClick={onClose}>
          Close
        </button>
      </p>
    </form>
  )
}

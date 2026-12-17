/**
 * Settings → My account → Profile: delete my account (#4294). Two steps, so one tap can't do it: "Delete account" opens
 * the question, and only "Yes, delete my account" deletes. The page says what goes and what stays before the reader
 * decides. What the API does: api/account_deletion.py.
 */
import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { deleteAccount } from '../../lib/account'
import { CONTACT_EMAIL, contactMailto } from '../../utils/contact'

// eslint-disable-next-line react-refresh/only-export-components
export const WHAT_GOES =
  'This deletes your account and everything saved with it: your email address, the places and topics you follow, your ' +
  'alerts, any official or community page you claimed and what you wrote there, and your phone number if you gave us one.'
// eslint-disable-next-line react-refresh/only-export-components
export const WHAT_STAYS = 'If you asked us to hide your name or remove a quote, it stays that way.'

/** 'unchanged': the API said it deleted nothing. 'unknown': no clear answer (signed out, connection lost). */
export type DeleteProblem = 'unchanged' | 'unknown'

/** Only the API's own 503 means nothing was deleted; a lost reply may have come after the account was gone. */
// eslint-disable-next-line react-refresh/only-export-components
export function deleteProblem(error: unknown): DeleteProblem {
  const status = (error as { response?: { status?: number } } | null)?.response?.status
  return status === 503 ? 'unchanged' : 'unknown'
}

export interface DeleteAccountViewProps {
  asking: boolean
  busy: boolean
  problem: DeleteProblem | null
  onAsk: () => void
  onKeep: () => void
  onDelete: () => void
}

export function DeleteAccountView({ asking, busy, problem, onAsk, onKeep, onDelete }: DeleteAccountViewProps) {
  const question = useRef<HTMLParagraphElement>(null)
  // The button that had focus is gone once the question shows, so move focus to the question.
  useEffect(() => {
    if (asking) question.current?.focus()
  }, [asking])

  return (
    <section
      className="rounded-lg border border-slate-200 bg-white px-4 py-4 shadow-sm"
      aria-labelledby="delete-account-heading"
      data-testid="delete-account"
    >
      <h2 id="delete-account-heading" className="text-base font-semibold text-slate-900">
        Delete account
      </h2>
      <p className="mt-2 text-sm text-slate-700">{WHAT_GOES}</p>
      <p className="mt-2 text-sm text-slate-700">{WHAT_STAYS}</p>
      {!asking ? (
        <button
          type="button"
          onClick={onAsk}
          className="mt-3 rounded-lg border border-red-700 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50"
        >
          Delete account
        </button>
      ) : (
        <div className="mt-3 rounded-lg bg-red-50 p-3">
          <p ref={question} tabIndex={-1} className="text-sm font-semibold text-slate-900 outline-none">
            Delete your account for good? This can&apos;t be undone.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              aria-disabled={busy}
              onClick={() => {
                if (!busy) onDelete()
              }}
              className="rounded-lg bg-red-700 px-4 py-2 text-sm font-medium text-white aria-disabled:opacity-50"
            >
              {busy ? 'Deleting…' : 'Yes, delete my account'}
            </button>
            <button
              type="button"
              aria-disabled={busy}
              onClick={() => {
                if (!busy) onKeep()
              }}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800"
            >
              Keep my account
            </button>
          </div>
        </div>
      )}
      {problem && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {problem === 'unchanged'
            ? "We couldn't delete your account, and nothing was changed. Please try again, or email"
            : "We can't tell whether your account was deleted. Reload this page to see if you're still signed in, or email"}{' '}
          <a href={contactMailto('Delete my account')} className="underline">
            {CONTACT_EMAIL}
          </a>{' '}
          and we&apos;ll do it for you.
        </p>
      )}
    </section>
  )
}

/** `onDeleted` runs once the account is gone: the page signs the reader out. */
export default function DeleteAccountPanel({ onDeleted }: { onDeleted: () => void }) {
  const [asking, setAsking] = useState(false)
  const remove = useMutation({ mutationFn: deleteAccount, retry: false, onSuccess: onDeleted })
  return (
    <DeleteAccountView
      asking={asking}
      busy={remove.isPending}
      problem={remove.isError ? deleteProblem(remove.error) : null}
      onAsk={() => {
        remove.reset()
        setAsking(true)
      }}
      onKeep={() => {
        remove.reset()
        setAsking(false)
      }}
      onDelete={() => remove.mutate()}
    />
  )
}

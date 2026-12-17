import { useEffect } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { confirmNewsletter, rememberConfirmed, type NewsletterConfirmed } from '../api/newsletter'
import { track } from '../lib/analytics'
import { NEWSLETTER_NAME } from '../utils/newsletter'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/**
 * `/newsletter/confirm?token=` (#4251): the page the confirmation email opens. One button starts the weekly email, so a mail
 * program that opens links by itself confirms nothing. As on `/unsubscribe`, the token leaves the address bar on arrival
 * and goes only to our API.
 */
const TOKEN_STATE = 'newsletterToken'

export function confirmToken(params: URLSearchParams, state: unknown): string {
  const fromQuery = params.get('token')
  if (fromQuery) return fromQuery.trim()
  const kept = (state as Record<string, unknown> | null)?.[TOKEN_STATE]
  return typeof kept === 'string' ? kept.trim() : ''
}

export type ConfirmState = 'ready' | 'done' | 'invalid'

const LINK = 'font-semibold text-teal-800 underline'

export function NewsletterConfirmView({ state, result, busy = false, failed = false, onConfirm }: {
  state: ConfirmState
  result?: NewsletterConfirmed | null
  busy?: boolean
  failed?: boolean
  onConfirm?: () => void
}) {
  return (
    <section className="px-4 py-16">
      <div className="mx-auto max-w-lg rounded-2xl bg-white p-8 text-center shadow">
        {state === 'ready' && (
          <>
            <h1 className="text-2xl font-bold text-[#354F52]">Start {NEWSLETTER_NAME}?</h1>
            <p className="mb-6 mt-2 text-gray-700">One email every Monday. Stop it anytime with the link in each one.</p>
            <button type="button" onClick={onConfirm} disabled={busy} className="min-h-[44px] rounded-lg bg-[#354F52] px-6 py-3 font-semibold text-white disabled:opacity-60">
              {busy ? 'Starting…' : 'Yes, send it to me'}
            </button>
            {failed && <p role="alert" className="mt-4 text-red-700">That didn&apos;t work. Please try again in a minute.</p>}
          </>
        )}
        {state === 'done' && result && (
          <div role="status">
            <h1 className="text-2xl font-bold text-[#354F52]">{result.status === 'already' ? 'You already get this one' : 'You’re signed up'}</h1>
            <p className="mt-2 text-gray-700">{NEWSLETTER_NAME} · {result.name} comes every Monday.</p>
            <p className="mt-6 flex flex-wrap justify-center gap-x-6 gap-y-2">
              <Link to={`/this-week/${encodeURIComponent(result.jurisdiction_id)}`} className={LINK}>View this week&apos;s edition</Link>
              <Link to={`/jurisdiction/${encodeURIComponent(result.jurisdiction_id)}`} className={LINK}>Open {result.name}</Link>
            </p>
          </div>
        )}
        {state === 'invalid' && (
          <>
            <h1 className="text-2xl font-bold text-[#354F52]">This link has expired or was already used</h1>
            <p className="mt-2 text-gray-700">If you pressed it before, you&apos;re signed up. Otherwise, sign up again from your town&apos;s page.</p>
            <p className="mt-6"><Link to="/your-town" className={LINK}>Find your town</Link></p>
          </>
        )}
      </div>
    </section>
  )
}

export default function NewsletterConfirm() {
  useDocumentTitle(`Start ${NEWSLETTER_NAME}`)
  const [params] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const token = confirmToken(params, location.state)
  useEffect(() => {
    if (params.has('token')) navigate(location.pathname, { replace: true, state: { [TOKEN_STATE]: token } })
  }, [params, location.pathname, navigate, token])
  const confirm = useMutation({
    mutationFn: () => confirmNewsletter(token),
    onSuccess: (r) => {
      if (!r) return
      rememberConfirmed(r.jurisdiction_id)
      // Counted here and only here: after the reader confirmed, and only when it turned something on.
      if (r.status === 'subscribed') track('subscribe_town_newsletter')
    },
  })
  const state: ConfirmState = !token || confirm.data === null ? 'invalid' : confirm.data ? 'done' : 'ready'
  return <NewsletterConfirmView state={state} result={confirm.data} busy={confirm.isPending} failed={confirm.isError} onConfirm={() => confirm.mutate()} />
}

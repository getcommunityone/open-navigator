import { useEffect } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { track } from '../lib/analytics'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/**
 * `/unsubscribe?token=` (#3576): the page every email's stop links open. It shows what the link stops, one button, then
 * a confirmation. No sign-in: the signed token is the permission. Mail apps' one-click button skips this page and posts
 * to the API directly.
 *
 * The token is a credential for one reader's email settings. It goes to our API only (`GET` in the query, `POST` in the
 * body). On arrival the page moves it from the address bar into the history entry's state, so a reload still works but
 * GA (which sends no automatic page_view here, see `index.html`), a screenshot or a shared address never carries it.
 * `lib/api.ts` puts only the path on its span.
 *
 * API: `api/routes/unsubscribe.py`. Design: web_docs/docs/development/weekly-email-and-alerts-design.md.
 */

export type UnsubscribeScope = 'place' | 'topic' | 'all'

/** `GET`/`POST /api/unsubscribe`: what the token stops, and whether it is stopped now. */
export interface UnsubscribeInfo {
  scope: UnsubscribeScope
  target_id: string | null
  label: string | null
  /** In words: "Our Town Weekly for Tuscaloosa", "alerts for Data centers", "all email from CommunityOne Navigator". */
  what: string
  stopped: boolean
}

/** The API's own words for a bad or altered link (design, "Unsubscribe"). */
export const INVALID_LINK = "This link isn't valid; sign in to change your email settings"

/** A 400 means the link isn't valid: that is an answer (null), not an error. */
function invalidAsNull(err: unknown): null {
  if ((err as { response?: { status?: number } })?.response?.status === 400) return null
  throw err
}

/** What the link would stop, or null when the link isn't valid. */
export async function fetchUnsubscribe(token: string): Promise<UnsubscribeInfo | null> {
  try {
    const res = await api.get<UnsubscribeInfo>('/unsubscribe', { params: { token } })
    return res.data
  } catch (err) {
    return invalidAsNull(err)
  }
}

/** Stop it now. Null when the link isn't valid. */
export async function confirmUnsubscribe(token: string): Promise<UnsubscribeInfo | null> {
  try {
    const res = await api.post<UnsubscribeInfo>('/unsubscribe', { token })
    return res.data
  } catch (err) {
    return invalidAsNull(err)
  }
}

/** GA `unsubscribe` content_type, the same values as `subscribe` uses for email (no id, no address). */
export function unsubscribeContentType(scope: UnsubscribeScope): 'weekly_email' | 'topic_alert' | 'all_email' {
  if (scope === 'place') return 'weekly_email'
  if (scope === 'topic') return 'topic_alert'
  return 'all_email'
}

export type UnsubscribeState = 'no-token' | 'loading' | 'invalid' | 'error' | 'ready' | 'done'

/** Which screen to show, from the link check and the button's result. */
export function unsubscribeState(args: {
  token: string
  checking: boolean
  checkFailed: boolean
  info: UnsubscribeInfo | null | undefined
  confirmed: UnsubscribeInfo | null | undefined
}): UnsubscribeState {
  if (!args.token) return 'no-token'
  if (args.confirmed === null) return 'invalid'
  if (args.confirmed) return 'done'
  if (args.checking) return 'loading'
  if (args.checkFailed) return 'error'
  if (args.info === null) return 'invalid'
  if (args.info?.stopped) return 'done'
  return args.info ? 'ready' : 'loading'
}

const TOKEN_STATE = 'unsubscribeToken'

/** The link's token: from `?token=` on arrival, then from the history entry's state once it has left the address bar. */
export function unsubscribeToken(params: URLSearchParams, state: unknown): string {
  const fromQuery = params.get('token')
  if (fromQuery) return fromQuery.trim()
  const fromState = (state as Record<string, unknown> | null)?.[TOKEN_STATE]
  return typeof fromState === 'string' ? fromState.trim() : ''
}

const BRAND = '#354F52'

export function UnsubscribeView({
  state,
  info,
  busy = false,
  failed = false,
  onConfirm,
}: {
  state: UnsubscribeState
  info?: UnsubscribeInfo | null
  busy?: boolean
  failed?: boolean
  onConfirm?: () => void
}) {
  let body
  if (state === 'loading') {
    body = (
      <>
        <h1 className="text-2xl font-bold mb-4" style={{ color: BRAND }}>Unsubscribe</h1>
        <p className="text-gray-600">Checking your link…</p>
      </>
    )
  } else if (state === 'ready' && info) {
    body = (
      <>
        <h1 className="text-2xl font-bold mb-6" style={{ color: BRAND }}>
          Stop {info.what}?
        </h1>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          className="px-6 py-3 rounded-lg text-white font-semibold disabled:opacity-60"
          style={{ backgroundColor: BRAND }}
        >
          {busy ? 'Unsubscribing…' : 'Unsubscribe'}
        </button>
        {failed && (
          <p role="alert" className="mt-4 text-red-700">
            That didn't work. Please try again in a minute.
          </p>
        )}
      </>
    )
  } else if (state === 'done' && info) {
    body = (
      <>
        <h1 className="text-2xl font-bold mb-4" style={{ color: BRAND }}>
          You're unsubscribed
        </h1>
        <p className="text-gray-700">You won't get {info.what} any more.</p>
        <p className="text-gray-500 text-sm mt-4">
          Changed your mind? Turn it back on in <Link to="/settings" className="underline">Settings</Link>.
        </p>
      </>
    )
  } else if (state === 'error') {
    body = (
      <>
        <h1 className="text-2xl font-bold mb-4" style={{ color: BRAND }}>Unsubscribe</h1>
        <p className="text-gray-700">We couldn't check this link right now. Please try again in a minute.</p>
      </>
    )
  } else {
    // no-token or invalid: the API's plain message, and the way to change settings without a link.
    body = (
      <>
        <h1 className="text-2xl font-bold mb-4" style={{ color: BRAND }}>Unsubscribe</h1>
        <p className="text-gray-700">{INVALID_LINK}.</p>
        <p className="mt-4">
          <Link to="/settings" className="underline" style={{ color: BRAND }}>
            Sign in to change your email settings
          </Link>
        </p>
      </>
    )
  }
  return (
    <section className="py-16 px-4">
      <div className="max-w-lg mx-auto bg-white rounded-2xl shadow p-8 text-center">{body}</div>
    </section>
  )
}

export default function Unsubscribe() {
  useDocumentTitle('Unsubscribe')
  const [params] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const token = unsubscribeToken(params, location.state)

  useEffect(() => {
    if (params.has('token')) navigate(location.pathname, { replace: true, state: { [TOKEN_STATE]: token } })
  }, [params, location.pathname, navigate, token])

  const check = useQuery({
    queryKey: ['unsubscribe', token],
    queryFn: () => fetchUnsubscribe(token),
    enabled: token !== '',
    retry: false,
    staleTime: Infinity,
    gcTime: 0,
  })
  const stop = useMutation({
    mutationFn: () => confirmUnsubscribe(token),
    onSuccess: (answer) => {
      if (answer) track('unsubscribe', { content_type: unsubscribeContentType(answer.scope) })
    },
  })

  const state = unsubscribeState({
    token,
    checking: check.isLoading,
    checkFailed: check.isError,
    info: check.data,
    confirmed: stop.data,
  })
  return (
    <UnsubscribeView
      state={state}
      info={stop.data ?? check.data}
      busy={stop.isPending}
      failed={stop.isError}
      onConfirm={() => stop.mutate()}
    />
  )
}

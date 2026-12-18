import { useId, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { confirmedPlaces, fetchNewsletterStatus, subscribeByEmail } from '../api/newsletter'
import { fetchPlace } from '../api/places'
import { useAuth } from '../contexts/AuthContext'
import { track } from '../lib/analytics'
import { useActionShown } from '../lib/actionReach'
import { NEWSLETTER_NAME } from '../utils/newsletter'
import FollowTargetButton from './FollowTargetButton'

/**
 * Get one town's weekly email with only an email address (#4251). One field, one press, on the page the reader is on.
 * Nothing is sent weekly until they press the link in the confirmation email, so nobody can sign up someone else.
 *
 * A signed-in reader gets the one-press follow instead, which brings the same email. So does everyone while this server
 * can't send real email: a form that can't work is never shown.
 */
export interface NewsletterSignupProps {
  jurisdictionId: string
  /** The town as people say it ("Tuscaloosa"). */
  placeName: string
  /** The line "View this week's edition"; off on the edition's own page. */
  showEditionLink?: boolean
  /** Show nothing, rather than the Follow button, when the form isn't offered (the page has its own follow). */
  formOnly?: boolean
  /** Outlined button: another action leads on this page. */
  quiet?: boolean
}

type Failure = { response?: { status?: number } }

/** What went wrong, in words the reader can act on. */
// eslint-disable-next-line react-refresh/only-export-components
export function signupError(err: unknown): string {
  const status = (err as Failure)?.response?.status
  if (status === 422) return 'That doesn’t look like an email address. Please check it.'
  if (status === 429) return 'That’s a lot of tries. Please wait an hour and try again.'
  if (status === 404) return 'We don’t have a weekly email for this place yet.'
  return 'That didn’t go through. Please try again in a minute.'
}

export default function NewsletterSignup(props: NewsletterSignupProps) {
  const { isAuthenticated, isLoading } = useAuth()
  const status = useQuery({
    queryKey: ['newsletter', 'status'],
    queryFn: fetchNewsletterStatus,
    staleTime: 10 * 60_000,
    retry: 0,
    enabled: !isLoading && !isAuthenticated,
  })
  if (isLoading || (!isAuthenticated && status.isPending)) return <div className="min-h-[44px]" aria-hidden="true" />
  if (isAuthenticated || !status.data?.available) {
    if (props.formOnly) return null
    // Signed in, following the town is how the weekly email comes, so the button says so. Signed out while this server
    // can't send email, it stays "Follow": no email can be promised (release review 2026-12-18).
    return (
      <FollowTargetButton
        targetType="place"
        targetId={props.jurisdictionId}
        name={props.placeName}
        showCount={false}
        quiet={props.quiet}
        label={isAuthenticated ? `Get ${NEWSLETTER_NAME}` : undefined}
      />
    )
  }
  if (confirmedPlaces().includes(props.jurisdictionId)) {
    return props.formOnly ? null : (
      <p className="text-gray-700" data-testid="newsletter-already">
        You get {NEWSLETTER_NAME} · {props.placeName} by email. To stop it, use the link at the end of any edition.
      </p>
    )
  }
  return <SignupForm {...props} />
}

function SignupForm({ jurisdictionId, placeName, showEditionLink = true, quiet = false }: NewsletterSignupProps) {
  const id = useId()
  const [email, setEmail] = useState('')
  const [website, setWebsite] = useState('')
  const send = useMutation({
    mutationFn: () => subscribeByEmail({ email: email.trim(), jurisdictionId, website }),
    onMutate: () => track('newsletter_signup_started'),
  })
  // Every place this box shows is about one town, so the page kind is `place` wherever it sits.
  const box = useRef<HTMLDivElement | null>(null)
  useActionShown(box, { recordType: 'place', actionType: 'newsletter', recordKey: jurisdictionId })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!send.isPending) send.mutate()
  }
  return (
    <div ref={box}>
    <SignupFormView
      id={id}
      placeName={placeName}
      jurisdictionId={jurisdictionId}
      email={email}
      website={website}
      state={send.isSuccess ? 'sent' : send.isPending ? 'sending' : 'form'}
      error={send.isError ? signupError(send.error) : null}
      showEditionLink={showEditionLink}
      quiet={quiet}
      onEmail={setEmail}
      onWebsite={setWebsite}
      onSubmit={submit}
      onAgain={() => send.reset()}
    />
    </div>
  )
}

export interface SignupFormViewProps {
  id: string
  placeName: string
  jurisdictionId: string
  email: string
  website: string
  state: 'form' | 'sending' | 'sent'
  error: string | null
  showEditionLink: boolean
  quiet: boolean
  onEmail: (v: string) => void
  onWebsite: (v: string) => void
  onSubmit: (e: FormEvent) => void
  onAgain: () => void
}

/** The form and its two answers (what the tests render). */
export function SignupFormView(p: SignupFormViewProps) {
  if (p.state === 'sent') {
    return (
      <div role="status" data-testid="newsletter-sent">
        <p className="font-semibold text-gray-900">Check your email</p>
        <p className="mt-1 text-gray-700">
          Press the link we sent to {p.email.trim()} to start {NEWSLETTER_NAME} · {p.placeName}. If you already get it, nothing changes and no email is sent.
        </p>
        <button type="button" onClick={p.onAgain} className="mt-1 min-h-[44px] text-sm font-semibold text-teal-800 underline">
          Use a different address
        </button>
      </div>
    )
  }
  const tone = p.quiet ? 'border border-[#354F52] bg-white text-[#354F52] hover:bg-gray-50' : 'bg-[#354F52] text-white hover:bg-[#2b4043]'
  return (
    <form onSubmit={p.onSubmit} data-testid="newsletter-signup" aria-label={`Get ${NEWSLETTER_NAME} for ${p.placeName}`}>
      <label htmlFor={`${p.id}-email`} className="mb-1 block text-sm font-semibold text-gray-800">
        Email address
      </label>
      <div className="flex max-w-xl flex-col gap-2 sm:flex-row">
        <input
          id={`${p.id}-email`}
          type="email"
          name="email"
          required
          maxLength={254}
          autoComplete="email"
          inputMode="email"
          value={p.email}
          onChange={(e) => p.onEmail(e.target.value)}
          aria-invalid={p.error ? true : undefined}
          aria-describedby={`${p.id}-note${p.error ? ` ${p.id}-error` : ''}`}
          className="min-h-[44px] w-full min-w-0 flex-1 rounded-lg border border-gray-400 bg-white px-3 text-base text-gray-900"
        />
        <button type="submit" disabled={p.state === 'sending'} className={`min-h-[44px] rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-60 ${tone}`}>
          {p.state === 'sending' ? 'Sending…' : `Get ${NEWSLETTER_NAME} — Free`}
        </button>
      </div>
      {/* A field people never see or reach; a script that fills every field fills it too. */}
      <div aria-hidden="true" className="absolute -left-[9999px] h-px w-px overflow-hidden">
        <label htmlFor={`${p.id}-website`}>Leave this empty</label>
        <input id={`${p.id}-website`} type="text" name="website" tabIndex={-1} autoComplete="off" value={p.website} onChange={(e) => p.onWebsite(e.target.value)} />
      </div>
      {p.error && (
        <p id={`${p.id}-error`} role="alert" className="mt-2 text-sm text-red-700">
          {p.error}
        </p>
      )}
      <p id={`${p.id}-note`} className="mt-2 text-sm text-gray-600">
        No account required. Unsubscribe anytime.
        {p.showEditionLink && (
          <>
            {' '}
            <Link to={`/this-week/${encodeURIComponent(p.jurisdictionId)}`} className="font-semibold text-teal-800 underline">
              View this week&apos;s edition
            </Link>
          </>
        )}
      </p>
    </form>
  )
}

/** The same form on a page that knows its town by name only (a story about one city). Shows nothing for an unknown town. */
export function NewsletterSignupByName({ stateCode, city }: { stateCode: string; city: string }) {
  const place = useQuery({
    queryKey: ['place', 'by-name', stateCode, city],
    queryFn: () => fetchPlace({ state: stateCode, city }),
    staleTime: 60 * 60_000,
    retry: 0,
  })
  const p = place.data
  if (!p || !['city', 'town'].includes(p.jurisdiction_type)) return null
  return (
    <div data-testid="newsletter-by-name">
      <p className="la-sub">Get {p.name}&apos;s week by email</p>
      <NewsletterSignup jurisdictionId={p.jurisdiction_id} placeName={p.name} />
    </div>
  )
}

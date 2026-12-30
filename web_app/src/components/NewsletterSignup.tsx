import { useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { confirmedPlaces, fetchNewsletterStatus, subscribeByEmail } from '../api/newsletter'
import { fetchPlace } from '../api/places'
import { useAuth } from '../contexts/AuthContext'
import { useReaderFollows } from './feed/useReaderFollows'
import { track } from '../lib/analytics'
import { useActionShown } from '../lib/actionReach'
import { useEmailPrefs } from '../lib/emailPrefs'
import { useFollowNotify, useSubscribeWeekly } from '../lib/follows'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { SUBSCRIPTIONS_PATH } from '../utils/headerPlace'
import { NEWSLETTER_NAME, newsletterFor } from '../utils/newsletter'
import { SignInToFollow, SIGN_IN_PROVIDERS } from './FollowTargetButton'
import WeeklyEmailSwitch from './WeeklyEmailSwitch'

/**
 * Get one town's weekly email (#4251, #5385). It starts as one Subscribe button: no address is asked for before the
 * reader taps it.
 *
 * - Signed out: the tap shows one address field. Nothing is sent weekly until they press the link in the confirmation
 *   email, so nobody can sign up someone else.
 * - Signed in: the tap asks them to confirm; no address field. "You're subscribed" shows only when the server says the
 *   email is on.
 * - While this server can't send the confirmation email, a signed-out tap says so and offers sign-in.
 * - `asked`: the tap was on another button for this email, which led here, so the box opens at the step after it (#5542).
 */
export interface NewsletterSignupProps {
  jurisdictionId: string
  /** The town as people say it ("Tuscaloosa"). */
  placeName: string
  /** The line "View this week's edition"; off on the edition's own page. */
  showEditionLink?: boolean
  /** Outlined button: another action leads on this page. */
  quiet?: boolean
  /** The button's words in place of "Subscribe" ("Get Tuscaloosa's weekly email", at the top of Home, #5484). */
  buttonLabel?: string
  /** A reader who already gets the email sees one short line, not the paragraph and switch (the top of Home, #5484). */
  brief?: boolean
  /** The reader has just pressed a button for this town's email that opens this box: no second Subscribe button to press. */
  asked?: boolean
  /** In a narrow box (beside the feed on Home, #5566): the form's button goes under the field at every width. */
  stacked?: boolean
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
  if (isAuthenticated) return <SignedIn {...props} />
  if (!status.data?.available) return <SignInToSubscribe {...props} />
  if (confirmedPlaces().includes(props.jurisdictionId)) {
    if (props.brief) return <BriefSubscribed placeName={props.placeName} />
    return (
      <p className="text-gray-700" data-testid="newsletter-already">
        You get {NEWSLETTER_NAME} · {props.placeName} by email. To stop it, use the link at the end of any edition.
      </p>
    )
  }
  return <ByEmail {...props} />
}

const tone = (quiet?: boolean) =>
  quiet ? 'border border-[#0f766e] bg-white text-[#0f766e] hover:bg-teal-50' : 'bg-[#0f766e] text-white hover:bg-[#115e59]'

export function SubscribeButton({ placeName, quiet, onClick, label }: { placeName: string; quiet?: boolean; onClick: () => void; label?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      // A label of its own names the town already, and the name read aloud has to hold the words shown (WCAG 2.5.3).
      aria-label={label ?? `Subscribe to ${newsletterFor(placeName)}`}
      data-testid="newsletter-subscribe"
      className={`min-h-[44px] rounded-lg px-5 py-2 text-base font-semibold ${tone(quiet)}`}
    >
      {label ?? 'Subscribe'}
    </button>
  )
}

/**
 * One line for a reader who already gets this town's email (`brief`). `settings`: a signed-in reader, who can change it
 * there; `allOff`: they stopped all email, so none will come.
 */
export function BriefSubscribed({ placeName, settings = false, allOff = false }: { placeName: string; settings?: boolean; allOff?: boolean }) {
  return (
    <p className="text-gray-800" role="status" data-testid="newsletter-brief">
      {allOff ? 'You stopped all email from us, so nothing will be sent.' : `You get ${newsletterFor(placeName)} by email on Mondays.`}
      {settings && (
        <>
          {' '}
          <Link to={SUBSCRIPTIONS_PATH} className="inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline">
            {allOff ? 'Turn it back on in Settings' : 'Change in Settings'}
          </Link>
        </>
      )}
    </p>
  )
}

function SignInToSubscribe({ jurisdictionId, placeName, quiet, buttonLabel, asked = false }: NewsletterSignupProps) {
  const { login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const [open, setOpen] = useState(asked)
  if (!open) return <SubscribeButton placeName={placeName} quiet={quiet} label={buttonLabel} onClick={() => setOpen(true)} />
  return (
    <div className="max-w-xl" data-testid="newsletter-sign-in">
      <p className="mb-2 text-gray-700">
        We can&apos;t sign you up with only an email address right now. {NEWSLETTER_NAME} is one email a week, on Mondays, and you can turn it off any time.
      </p>
      <SignInToFollow who={` to ${newsletterFor(placeName)}`} verb="subscribe" login={login} returnTo={window.location.href} follow={{ type: 'place', id: jurisdictionId, name: placeName }} providers={providers} />
    </div>
  )
}

function SignedIn({ jurisdictionId, placeName, quiet, buttonLabel, brief, asked = false }: NewsletterSignupProps) {
  const { user } = useAuth()
  const [asking, setAsking] = useState(asked)
  const current = useFollowNotify('place', jurisdictionId, { enabled: true })
  const { prefs } = useEmailPrefs()
  const subscribe = useSubscribeWeekly(jurisdictionId, placeName)
  const follows = useReaderFollows().follows.some((f) => f.target_type === 'place' && f.target_id === jurisdictionId)
  if (current.on) {
    if (brief) return <BriefSubscribed placeName={placeName} settings allOff={prefs?.all_off === true} />
    return (
      <SubscribedView placeName={placeName} allOff={prefs?.all_off === true}>
        <WeeklyEmailSwitch targetId={jurisdictionId} name={placeName} />
      </SubscribedView>
    )
  }
  if (follows) {
    return (
      <div role="status" data-testid="newsletter-followed">
        <p className="mb-2 text-gray-800">You follow {placeName}. Its weekly email is off.</p>
        <WeeklyEmailSwitch targetId={jurisdictionId} name={placeName} />
      </div>
    )
  }
  if (!asking) return <SubscribeButton placeName={placeName} quiet={quiet} label={buttonLabel} onClick={() => setAsking(true)} />
  return (
    <ConfirmSubscribeView
      placeName={placeName}
      email={user?.email}
      busy={subscribe.isPending}
      error={subscribe.isError}
      onConfirm={() => subscribe.mutate()}
      onCancel={() => {
        subscribe.reset()
        setAsking(false)
      }}
    />
  )
}

/** The server says this place's weekly email is on. `allOff`: the reader stopped all email, so none will come. */
export function SubscribedView({ placeName, allOff, children }: { placeName: string; allOff: boolean; children?: ReactNode }) {
  return (
    <div role="status" data-testid="newsletter-subscribed">
      {allOff ? (
        <p className="mb-2 text-gray-800">
          You stopped all email from us, so nothing will be sent until you turn it back on in{' '}
          <Link to={SUBSCRIPTIONS_PATH} className="font-semibold text-teal-800 underline">
            Settings
          </Link>
          .
        </p>
      ) : (
        <p className="mb-2 text-gray-800">
          You&apos;re subscribed to {newsletterFor(placeName)}: one email a week, on Mondays. Turn it off here or with the link in any email.
        </p>
      )}
      {children}
    </div>
  )
}

export function ConfirmSubscribeView(p: { placeName: string; email?: string; busy: boolean; error: boolean; onConfirm: () => void; onCancel: () => void }) {
  return (
    <div className="max-w-xl" data-testid="newsletter-confirm" role="group" aria-label={`Subscribe to ${newsletterFor(p.placeName)}`}>
      <p className="text-gray-800">
        Send {newsletterFor(p.placeName)} to {p.email || 'your account’s email address'}? One email a week, on Mondays. You can turn it off here or with the link in any email.
      </p>
      <div className="mt-2 flex flex-wrap gap-3">
        <button type="button" autoFocus onClick={p.onConfirm} disabled={p.busy} className={`min-h-[44px] rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-60 ${tone()}`}>
          {p.busy ? 'Subscribing…' : 'Yes, subscribe me'}
        </button>
        <button type="button" onClick={p.onCancel} className="min-h-[44px] text-sm font-semibold text-teal-800 underline">
          Cancel
        </button>
      </div>
      {p.error && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          That didn&apos;t go through, so you are not subscribed. Please try again.
        </p>
      )}
    </div>
  )
}

function ByEmail(props: NewsletterSignupProps) {
  const [open, setOpen] = useState(props.asked ?? false)
  // Every place this box shows is about one town, so the page kind is `place` wherever it sits.
  const box = useRef<HTMLDivElement | null>(null)
  useActionShown(box, { recordType: 'place', actionType: 'newsletter', recordKey: props.jurisdictionId })
  return <div ref={box}>{open ? <SignupForm {...props} /> : <SubscribeButton placeName={props.placeName} quiet={props.quiet} label={props.buttonLabel} onClick={() => setOpen(true)} />}</div>
}

function SignupForm({ jurisdictionId, placeName, showEditionLink = true, quiet = false, stacked = false }: NewsletterSignupProps) {
  const id = useId()
  const [email, setEmail] = useState('')
  const [website, setWebsite] = useState('')
  const send = useMutation({
    mutationFn: () => subscribeByEmail({ email: email.trim(), jurisdictionId, website }),
    onMutate: () => track('newsletter_signup_started'),
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!send.isPending) send.mutate()
  }
  return (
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
      stacked={stacked}
      onEmail={setEmail}
      onWebsite={setWebsite}
      onSubmit={submit}
      onAgain={() => send.reset()}
    />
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
  stacked?: boolean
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
  return (
    <form onSubmit={p.onSubmit} data-testid="newsletter-signup" aria-label={`Get ${NEWSLETTER_NAME} for ${p.placeName}`}>
      <label htmlFor={`${p.id}-email`} className="mb-1 block text-sm font-semibold text-gray-800">
        Email address
      </label>
      <div className={`flex max-w-xl flex-col gap-2 ${p.stacked ? '' : 'sm:flex-row'}`}>
        <input
          id={`${p.id}-email`}
          type="email"
          name="email"
          required
          maxLength={254}
          autoComplete="email"
          autoFocus
          inputMode="email"
          value={p.email}
          onChange={(e) => p.onEmail(e.target.value)}
          aria-invalid={p.error ? true : undefined}
          aria-describedby={`${p.id}-note${p.error ? ` ${p.id}-error` : ''}`}
          className={`min-h-[44px] w-full min-w-0 rounded-lg border border-gray-400 bg-white px-3 text-base text-gray-900 ${p.stacked ? '' : 'flex-1'}`}
        />
        <button type="submit" disabled={p.state === 'sending'} className={`min-h-[44px] rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-60 ${tone(p.quiet)}`}>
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
        No account required. One email a week, on Mondays, after you press the link we send you. To stop it, use the link at the end of any email.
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

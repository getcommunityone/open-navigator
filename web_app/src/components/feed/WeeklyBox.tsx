// The weekly email beside the feed (#5566): one button. Signed in, it turns the email on or off with one press, and says
// which address it goes to. Signed out, it opens the sign-up step, and only then is an address asked for. With no town known it
// opens the town picker. While this server can't take a sign-up by email, it says so in a line.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchNewsletterStatus } from '../../api/newsletter'
import { useAuth } from '../../contexts/AuthContext'
import { useEmailPrefs } from '../../lib/emailPrefs'
import { useFollowNotify, useSubscribeWeekly } from '../../lib/follows'
import { SUBSCRIPTIONS_PATH } from '../../utils/headerPlace'
import { newsletterTitle } from '../../utils/newsletter'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import type { HomeTown } from '../home/HomeHero'
import NewsletterSignup from '../NewsletterSignup'
import { useReaderFollows } from './useReaderFollows'

const base = 'min-h-[44px] rounded-full px-5 text-[15px] font-bold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-900 aria-disabled:opacity-60'
const solid = `${base} border-0 bg-[#0f766e] text-white hover:bg-[#115e59]`
const outlined = `${base} border border-[#0f766e] bg-white text-[#0f766e] hover:bg-teal-50`
const link = 'inline-flex min-h-[44px] items-center border-0 bg-transparent p-0 text-sm font-semibold text-teal-800 underline'
const words = 'm-0 text-[15px] text-stone-800'

const Room = () => <div className="min-h-[72px]" aria-hidden="true" />

export interface WeeklySwitchViewProps {
  townName: string
  email: string | null | undefined
  on: boolean
  /** They stopped all our email, so none is sent whatever this says. */
  allOff: boolean
  /** The reader follows the town already: turning the email on follows it, and that is said first when it is news. */
  followed: boolean
  busy: boolean
  error: boolean
  onSet: (on: boolean) => void
}

/** On or off, the address, and one button. Pure, so every state is tested without a request. */
export function WeeklySwitchView({ townName, email, on, allOff, followed, busy, error, onSet }: WeeklySwitchViewProps) {
  const address = <strong className="[overflow-wrap:anywhere]">{email || 'your account’s email address'}</strong>
  if (allOff) {
    return (
      <p className={words} data-testid="weekly-all-off">
        You stopped all email from us, so nothing is sent. <Link to={SUBSCRIPTIONS_PATH} className={link}>Change it in Settings</Link>
      </p>
    )
  }
  return (
    <div className="flex flex-wrap items-center gap-x-3">
      <p role="status" className={`${words} min-w-[150px] flex-1`} data-testid="weekly-state">
        {on ? <><strong>On.</strong> It goes to {address}.</> : <><strong>Off.</strong> Turn it on and it goes to {address}.</>}
        {!on && !followed && ` You’ll also follow ${townName}.`}
      </p>
      {/* Never `disabled` while it saves: that drops a keyboard reader's focus back to the top of the page. */}
      <button type="button" className={`shrink-0 ${on ? outlined : solid}`} aria-disabled={busy || undefined} onClick={() => !busy && onSet(!on)} aria-label={`Turn ${on ? 'off' : 'on'} the weekly email for ${townName}`} data-testid="weekly-turn">
        {on ? 'Turn off' : 'Turn on'}
      </button>
      {error && <p role="alert" className="m-0 mt-2 basis-full text-sm font-semibold text-red-700">That didn’t go through. Please try again.</p>}
    </div>
  )
}

function WeeklySwitch({ townName, placeId }: { townName: string; placeId: string }) {
  const { user } = useAuth()
  const current = useFollowNotify('place', placeId, { enabled: true })
  const subscribe = useSubscribeWeekly(placeId, townName)
  const { prefs } = useEmailPrefs()
  const { follows } = useReaderFollows()
  if (current.on === null) {
    return current.unread ? <p role="alert" className={words}>We couldn’t read your setting just now. <Link to={SUBSCRIPTIONS_PATH} className={link}>Open Settings</Link></p> : <Room />
  }
  return (
    <WeeklySwitchView
      townName={townName}
      email={user?.email}
      on={current.on}
      allOff={prefs?.all_off === true}
      followed={follows.some((f) => f.target_type === 'place' && f.target_id === placeId)}
      busy={subscribe.isPending || current.busy}
      error={current.on ? current.error : subscribe.isError}
      onSet={(on) => (on ? subscribe.mutate() : current.set(false))}
    />
  )
}

/** Signed out, with sign-up by email switched off on this server: one line, and the way that does work. */
function NoSignUp({ town, placeId }: { town: HomeTown; placeId: string }) {
  const [open, setOpen] = useState(false)
  const step = useRef<HTMLDivElement>(null)
  // The button pressed is gone, so the step it opened takes its focus.
  useEffect(() => {
    if (open) step.current?.focus({ preventScroll: true })
  }, [open])
  if (open) return <div ref={step} tabIndex={-1} className="outline-none"><NewsletterSignup jurisdictionId={placeId} placeName={town.name} showEditionLink={false} brief asked /></div>
  return (
    <>
      <p className={words} data-testid="weekly-unavailable">Sign-up by email isn’t open yet.</p>
      <button type="button" className={link} onClick={() => setOpen(true)}>Sign in to get it</button>
    </>
  )
}

export default function WeeklyBox({ town, placeId, pending = false, asked = false, onAsk }: {
  town: HomeTown | null
  /** The town's record. Undefined while it loads (`pending`) and for a town we hold none of. */
  placeId: string | undefined
  pending?: boolean
  /** The reader pressed "Get weekly email" before they had a town, so the box opens at the step after it. */
  asked?: boolean
  onAsk?: () => void
}) {
  const { isAuthenticated, isLoading } = useAuth()
  // The site's own sign-up reads the same answer under the same key.
  const status = useQuery({ queryKey: ['newsletter', 'status'], queryFn: fetchNewsletterStatus, staleTime: 10 * 60_000, retry: 0, enabled: !isLoading && !isAuthenticated })
  const off = !isLoading && !isAuthenticated && !status.isPending && !status.data?.available
  return (
    <section id="town" className="scroll-mt-[var(--site-header-h,104px)] rounded-2xl border border-[#99f6e4] bg-[#f0fdfa] p-4" aria-labelledby="weekly-box-h" data-testid="home-weekly-box">
      <h2 id="weekly-box-h" className="m-0 font-display text-lg font-bold text-stone-900">{town ? newsletterTitle(town.name) : 'Get your town’s weekly email'}</h2>
      <p className="m-0 mb-2 mt-0.5 text-sm text-stone-700"><strong>Free.</strong> One email a week, on Mondays<span className="max-[639px]:hidden">: votes and meeting highlights{town ? ` for ${town.name}` : ''}</span>.</p>
      {!town ? (
        <>
          <button
            type="button"
            className={solid}
            data-testid="weekly-pick-town"
            onClick={() => {
              onAsk?.()
              window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))
            }}
          >
            Get weekly email
          </button>
          <p className="m-0 mt-1 text-sm text-stone-700">Choose your town first.</p>
        </>
      ) : !placeId ? (
        pending ? <Room /> : <p className={words}>We don’t have a weekly email for {town.name} yet.</p>
      ) : isAuthenticated ? (
        <WeeklySwitch key={placeId} townName={town.name} placeId={placeId} />
      ) : off ? (
        <NoSignUp key={placeId} town={town} placeId={placeId} />
      ) : (
        <NewsletterSignup key={placeId} jurisdictionId={placeId} placeName={town.name} showEditionLink={false} brief asked={asked} stacked buttonLabel="Get weekly email" />
      )}
    </section>
  )
}

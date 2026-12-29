import { useOfferedProviders } from '../hooks/useOfferedProviders'
/**
 * Follow button for a place, a local leader or a topic (#3569), on the place page, the person page and People Finder.
 *
 * - Signed in: Follow / Following (hover or focus: Unfollow). The count beside it is the server's real number; while it
 *   loads, or if it can't be loaded, nothing is shown (never a stand-in number).
 * - Signed out: no count (so anonymous views never wake the database); the click opens a small sign-in prompt, and
 *   signing in returns to this page with the target followed (#5593, `lib/pendingFollow.ts`).
 * - Every follow and unfollow shows a message with Undo (`lib/notice.ts`).
 * - A target the API doesn't serve (the count answers 404, for a signed-in reader) shows no button at all.
 * - GA `subscribe` fires from `useFollow` only after the server confirms a new follow.
 * - A place (#3577): before the click the button says the follow brings the weekly email ("Follow · you'll get This
 *   week in [place] by email on Mondays"); once followed, the weekly email switch shows beside it (`emailSwitch`).
 * - A topic (#3578): the same, for its alerts ("Follow · you'll get an alert when [topic] is on an agenda in a place you
 *   follow"); once followed, the alerts switch, and "Follow a place…" when the reader follows no place.
 */
import { useState } from 'react'
import { CheckIcon } from '@heroicons/react/24/solid'
import { UserPlusIcon, UserMinusIcon } from '@heroicons/react/24/outline'
import { useAuth } from '../contexts/AuthContext'
import { useFollow, type FollowTargetType } from '../lib/follows'
import type { FollowToKeep } from '../lib/pendingFollow'
import { topicPhrase } from '../utils/rankings'
import { newsletterFor } from '../utils/newsletter'
import WeeklyEmailSwitch from './WeeklyEmailSwitch'
import TopicAlertSwitch from './TopicAlertSwitch'

// eslint-disable-next-line react-refresh/only-export-components
export const SIGN_IN_PROVIDERS: { id: string; name: string }[] = [
  { id: 'google', name: 'Google' },
  { id: 'facebook', name: 'Facebook' },
  { id: 'github', name: 'GitHub' },
]

const NOUN: Record<FollowTargetType, string> = {
  place: 'place',
  leader: 'leader',
  topic: 'topic',
}

export interface FollowTargetButtonProps {
  targetType: FollowTargetType
  targetId: string | null | undefined
  /** The target's name, for the button's accessible label ("Follow Testville"). */
  name?: string | null
  stateCode?: string | null
  showCount?: boolean
  compact?: boolean
  /** Whether the reader follows it, when the page already loaded their follows (lists); otherwise asked per target. */
  following?: boolean
  /** A place or a topic: show the email line before following and the switch after (#3577, #3578). Lists that show
   * their own switch turn it off. */
  emailSwitch?: boolean
  /** Outlined instead of filled before following: another action on the page leads (#4252). */
  quiet?: boolean
  /** The word before following, in place of "Follow" ("Get Our Town Weekly", where following is how the email comes). */
  label?: string
  /** The button sits in the caller's own wrapping row (a feed card, #5479): the button, the email line and the sign-in
   * prompt are laid out as that row's items, so the prompt opens on its own line and the buttons beside it stay where
   * they are. A row is tight, so the email line is the short one (`WEEKLY_EMAIL_SHORT`) and the switch is left to the
   * place's page and Settings → Following. */
  inRow?: boolean
}

/** What a place's follow button says before the click in a card's row (#5479): the weekly email promise, in the words
 * Reels uses for its own Follow. Following turns the email on, so the reader is told first. */
// eslint-disable-next-line react-refresh/only-export-components
export const WEEKLY_EMAIL_SHORT = 'Turns on its weekly email'

/** What a place's follow button says before the click (#3577): following it brings the weekly email. */
// eslint-disable-next-line react-refresh/only-export-components
export function weeklyEmailPromise(name?: string | null): string {
  return `you'll get ${newsletterFor(name)} by email on Mondays`
}

/** What a topic's follow button says before the click (#3578): following it brings alerts, from the places you follow. */
// eslint-disable-next-line react-refresh/only-export-components
export function topicAlertPromise(name?: string | null): string {
  // #4566: the topic reads mid-sentence in lower case ("data centers", "ICE detainers" keeps its capitals).
  return `you'll get an alert when an agenda in a place you follow lists ${name ? topicPhrase(name) : 'this topic'}`
}

/** What a click does: signed out opens the sign-in prompt; signed in follows or unfollows. */
// eslint-disable-next-line react-refresh/only-export-components
export function followClickAction(signedIn: boolean, following: boolean): 'prompt' | 'follow' | 'unfollow' {
  if (!signedIn) return 'prompt'
  return following ? 'unfollow' : 'follow'
}

/** What following brings, said in the prompt itself, before the reader presses a provider (#5593). */
// eslint-disable-next-line react-refresh/only-export-components
export function followBrings({ type, name }: FollowToKeep, verb: string): string {
  if (type === 'place') return verb === 'subscribe' ? ` Signing in follows ${name || 'this place'} and turns on its weekly email.` : ' Following it turns on its weekly email, sent on Mondays.'
  return type === 'topic' ? ' Following it turns on its alerts: we tell you when an agenda in a place you follow lists it.' : ''
}

/** The sign-in prompt a signed-out click opens. Signing in comes back to this page (`returnTo`). */
export function SignInToFollow({
  who,
  login,
  returnTo,
  follow,
  verb = 'follow',
  providers = SIGN_IN_PROVIDERS,
}: {
  who: string
  login: (provider: string, returnTo?: string, follow?: FollowToKeep) => void
  returnTo: string
  /** What the reader pressed Follow on: pressing a provider keeps it, and they come back with it followed (#5593). */
  follow?: FollowToKeep
  /** What signing in lets the reader do: follow (the default), save a favorite place (#2895) or see alerts (#4295). */
  verb?: 'follow' | 'save' | 'see' | 'subscribe'
  /** #4086: the sign-in methods set up on this site, from the caller's `useOfferedProviders` (a plain function stays
   *  hook-free so it can be rendered on its own). */
  providers?: readonly { id: string; name: string }[]
}) {
  return (
    <div role="dialog" aria-label={`Sign in to ${verb}`} className="rounded-lg border border-gray-200 bg-white p-3 shadow-sm">
      <p className="text-sm text-gray-700 mb-2">Sign in to {verb}{who}.{follow && followBrings(follow, verb)} You&apos;ll come back to this page.</p>
      <div className="flex flex-wrap gap-2">
        {providers.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => login(p.id, returnTo, follow)}
            className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100"
          >
            Continue with {p.name}
          </button>
        ))}
      </div>
    </div>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function followerLabel(count: number): string {
  return `${count.toLocaleString()} ${count === 1 ? 'follower' : 'followers'}`
}

export default function FollowTargetButton({
  targetType,
  targetId,
  name,
  stateCode,
  showCount = true,
  compact = false,
  following: knownFollowing,
  emailSwitch = true,
  quiet = false,
  label,
  inRow = false,
}: FollowTargetButtonProps) {
  // #4086: only the sign-in methods set up on this site.
  const offeredProviders = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const { isAuthenticated, isLoading: authLoading, login } = useAuth()
  const [prompt, setPrompt] = useState(false)
  const [hover, setHover] = useState(false)
  const f = useFollow(targetType, targetId, {
    signedIn: isAuthenticated,
    name,
    stateCode,
    showCount,
    following: knownFollowing,
  })

  if (!targetId || !f.available) return null

  const who = name ? ` ${name}` : ` this ${NOUN[targetType]}`
  const onClick = () => {
    if (followClickAction(isAuthenticated, f.following) === 'prompt') {
      setPrompt((p) => !p)
      return
    }
    // The answer first ("Following"); "Unfollow" waits for the next time the pointer comes to the button.
    setHover(false)
    f.toggle()
  }

  const following = f.following
  const weekly = targetType === 'place' && emailSwitch
  const alerts = targetType === 'topic' && emailSwitch
  const promise = weekly ? (inRow ? WEEKLY_EMAIL_SHORT : weeklyEmailPromise(name)) : alerts ? topicAlertPromise(name) : null
  const promiseId = `follow-email-${targetType}-${targetId}`
  const word = following ? (hover ? 'Unfollow' : 'Following') : (label ?? 'Follow')
  const Icon = following ? (hover ? UserMinusIcon : CheckIcon) : UserPlusIcon
  const size = compact ? 'px-4 py-1.5 rounded-full text-sm' : 'px-4 py-2 rounded-lg text-sm min-h-[44px]'
  const tone = following
    ? hover
      ? 'bg-red-50 border-red-300 text-red-700'
      : 'bg-white border-gray-300 text-gray-700'
    : quiet
      ? 'bg-white border-[#0f766e] text-[#0f766e] hover:bg-teal-50'
      : 'bg-[#0f766e] border-[#0f766e] text-white hover:bg-[#115e59]'

  return (
    <div className={inRow ? 'contents' : 'inline-flex flex-col items-start gap-2'} data-testid="follow-target">
      <div className={inRow ? 'contents' : 'inline-flex items-center gap-3'}>
        <button
          type="button"
          onClick={onClick}
          // Never `disabled` while it saves: that drops the keyboard's place on the page, and the way to Undo with it.
          className={`inline-flex items-center gap-1.5 font-semibold border transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${size} ${tone}${f.busy ? ' ld-busy' : ''}`}
          aria-busy={f.busy || undefined}
          aria-disabled={f.busy || undefined}
          disabled={authLoading}
          aria-pressed={isAuthenticated ? following : undefined}
          aria-label={following ? `Unfollow${who}` : label ? (name && label.includes(name) ? label : `${label} · ${name || `this ${NOUN[targetType]}`}`) : `Follow${who}`}
          aria-expanded={!isAuthenticated ? prompt : undefined}
          aria-describedby={promise && !following ? promiseId : undefined}
          onMouseEnter={() => setHover(true)}
          onMouseLeave={() => setHover(false)}
          onFocus={() => setHover(true)}
          onBlur={() => setHover(false)}
        >
          <Icon className="h-4 w-4" aria-hidden="true" />
          <span>{word}</span>
        </button>
        {promise && !following && (
          <span id={promiseId} className={inRow ? 'text-xs text-stone-600' : 'text-sm text-gray-600'} data-testid="follow-email-promise">
            {inRow ? promise : <>· {promise}</>}
          </span>
        )}
        {showCount && f.count !== null && (
          <span className="text-sm text-gray-600" data-testid="follower-count">
            {followerLabel(f.count)}
          </span>
        )}
      </div>
      {weekly && following && !inRow && <WeeklyEmailSwitch targetId={targetId} name={name} />}
      {alerts && following && !inRow && <TopicAlertSwitch targetId={targetId} name={name} />}
      {f.error && (
        <p role="alert" className="text-sm text-red-700">
          That didn&apos;t save. Please try again.
        </p>
      )}
      {prompt && !isAuthenticated && <SignInToFollow who={name && targetType === 'topic' ? ` ${topicPhrase(name)}` : who} login={login} returnTo={window.location.href} follow={{ type: targetType, id: targetId, name: name ?? '' }} providers={offeredProviders} />}
    </div>
  )
}

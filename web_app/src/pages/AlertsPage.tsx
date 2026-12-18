// #4295: the signed-in reader's alerts on the website. Each is a posted agenda or official notice that names a topic they
// follow, in a place they follow. Opening the page marks them read; the "New" marks stay until it is opened again.
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import MeetingActions from '../components/actions/MeetingActions'
import { SIGN_IN_PROVIDERS, SignInToFollow } from '../components/FollowTargetButton'
import { useAuth } from '../contexts/AuthContext'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { formatDay } from '../lib/governingBodies'
import { alertMeeting, useMarkAlertsRead, useSiteAlerts, type SiteAlert, type SiteAlerts } from '../lib/siteAlerts'
import { SUBSCRIPTIONS_PATH } from '../utils/headerPlace'

export const WHAT_IS_AN_ALERT = 'We tell you when a topic you follow is on a posted agenda or an official notice in a place you follow.'
export const NOTHING_NOW = 'Nothing is coming up on your topics in your places right now. We look again each time you visit.'
export const CANT_LOAD = 'Your alerts can’t be loaded right now.'

const linkStyle = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-4'

function AlertRow({ a }: { a: SiteAlert }) {
  const when = [formatDay(a.date), a.time].filter(Boolean).join(', ')
  return (
    <li className="border-t border-gray-200 py-4">
      <p className="text-sm text-gray-700">
        {a.is_new && <strong className="mr-2 rounded bg-red-700 px-1.5 py-0.5 text-xs font-bold text-white">New</strong>}
        <Link to={`/stories/${encodeURIComponent(a.topic_slug)}`} className="font-semibold text-teal-800 hover:underline">
          {a.topic_name}
        </Link>
        {' · '}
        {a.where}
      </p>
      <h2 className="mt-1 text-lg font-semibold text-gray-900">{a.title}</h2>
      <p className="text-gray-700">
        {when}
        {a.tentative && ' (may change)'}
        {a.body && ` · ${a.body}`}
      </p>
      <a href={a.url} target="_blank" rel="noopener noreferrer" className={linkStyle} aria-label={`${a.source_label} for ${a.title}, ${when}`}>
        {a.source_label} ↗
      </a>
      <MeetingActions item={alertMeeting(a)} topic={a.topic_slug} subject={a.topic_name} />
    </li>
  )
}

/** What the reader still has to follow: an alert needs a topic and a place. */
function StillToFollow({ topic, place }: { topic: boolean; place: boolean }) {
  return (
    <div data-testid="alerts-still-to-follow">
      <p className="text-gray-900">
        {!topic && !place ? 'Follow a topic and a place to get alerts.' : topic ? 'Now follow a place to get alerts.' : 'Now follow a topic, with its alerts on, to get alerts.'}
      </p>
      <p className="flex flex-wrap gap-x-5">
        {!place && (
          <Link to="/your-town" className={linkStyle}>
            Find your town
          </Link>
        )}
        {!topic && (
          <Link to="/stories" className={linkStyle}>
            Choose a topic
          </Link>
        )}
      </p>
    </div>
  )
}

export function AlertsList({ data }: { data: SiteAlerts }) {
  if (!data.follows_topic || !data.follows_place) return <StillToFollow topic={data.follows_topic} place={data.follows_place} />
  if (data.items.length === 0) return <p className="text-gray-900">{NOTHING_NOW}</p>
  return (
    <>
      <ol className="list-none p-0">
        {data.items.map((a) => (
          <AlertRow key={a.alert_match_id} a={a} />
        ))}
      </ol>
      {data.total > data.items.length && (
        <p className="text-sm text-gray-700">
          Showing the soonest {data.items.length} of {data.total.toLocaleString('en-US')}.
        </p>
      )}
    </>
  )
}

export default function AlertsPage() {
  const { user, isLoading, login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const q = useSiteAlerts(user?.id)
  const { mutate: markRead } = useMarkAlertsRead(user?.id)
  const unread = q.data?.unread ?? 0
  useEffect(() => {
    if (unread > 0) markRead()
  }, [unread, markRead])

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-6">
      <h1 className="text-2xl font-bold text-gray-900">Your alerts</h1>
      <p className="mb-4 mt-1 text-gray-700">{WHAT_IS_AN_ALERT}</p>
      {!user && !isLoading && (
        <SignInToFollow who=" your alerts" verb="see" login={login} returnTo={window.location.href} providers={providers} />
      )}
      {(isLoading || q.isLoading) && (
        <p role="status" className="text-gray-700">
          Loading your alerts…
        </p>
      )}
      {user && q.isError && (
        <div role="alert">
          <p className="text-gray-900">{CANT_LOAD}</p>
          <button type="button" onClick={() => void q.refetch()} className={linkStyle}>
            Try again
          </button>
        </div>
      )}
      {user && q.data && <AlertsList data={q.data} />}
      {user && (
        <p className="mt-4 border-t border-gray-200 pt-2">
          <Link to={SUBSCRIPTIONS_PATH} className={linkStyle}>
            Change what you follow, or get alerts by email
          </Link>
        </p>
      )}
    </div>
  )
}

// #4216: "Follow my neighborhood", after a location answer. It says what is saved before the reader presses it: the Census
// block group, never the location.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { useFollowNeighborhood, useMyNeighborhood, useStopNeighborhood } from '../lib/myNeighborhood'
import { SIGN_IN_PROVIDERS, SignInToFollow } from './FollowTargetButton'

export const WHAT_WE_SAVE =
  'We save only your Census block group, an area of about 600 to 3,000 people. We never save your location.'
export const SHARE_AGAIN = 'You’ll need to find it again after you sign in, because we don’t keep it.'
export const FOLLOWING = 'This is My block. Home and Reels open on it when you are signed in.'
export const CANT_SAVE = 'That didn’t work. Please try again in a few minutes.'

const main = 'min-h-[44px] rounded-xl border-2 border-[#0f766e] bg-[#0f766e] px-5 text-base font-bold text-white hover:bg-[#115e59] disabled:opacity-60'
const button = 'min-h-[44px] rounded-xl border-2 border-[#0f766e] bg-white px-5 text-base font-bold text-[#0f766e] hover:bg-teal-50 disabled:opacity-60'

export function StopFollowing() {
  const { user } = useAuth()
  const stop = useStopNeighborhood(user?.id)
  return (
    <div>
      <button type="button" className={button} disabled={stop.isPending} onClick={() => stop.mutate()}>
        {stop.isPending ? 'Stopping…' : 'Stop following this neighborhood'}
      </button>
      {stop.isError && (
        <p role="alert" className="mt-2 text-gray-900">
          {CANT_SAVE}
        </p>
      )}
    </div>
  )
}

export default function NeighborhoodFollow({ geoid }: { geoid: string }) {
  const { user, login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const [asking, setAsking] = useState(false)
  const mine = useMyNeighborhood(user?.id)
  const follow = useFollowNeighborhood(user?.id)
  const saved = mine.data?.following && mine.data.block_group_geoid === geoid

  return (
    <section aria-labelledby="follow-neighborhood" className="rounded-xl border-2 border-teal-700 bg-teal-50 p-4">
      <h2 id="follow-neighborhood" className="text-xl font-bold text-gray-900">
        Make this My block
      </h2>
      <div role="status">{saved && <p className="mt-1 text-gray-900">{FOLLOWING} <Link to="/?scope=block" className="font-semibold text-teal-800 underline">Open My block</Link></p>}</div>
      <p className="mb-3 mt-1 text-gray-700">{WHAT_WE_SAVE}</p>
      {saved ? (
        <StopFollowing />
      ) : (
        <button
          type="button"
          className={main}
          disabled={follow.isPending}
          aria-expanded={user ? undefined : asking}
          onClick={() => (user ? follow.mutate(geoid) : setAsking((v) => !v))}
        >
          {follow.isPending ? 'Saving…' : mine.data?.following ? 'Use this one instead' : 'Save as My block'}
        </button>
      )}
      {!user && asking && (
        <div className="mt-3">
          <SignInToFollow who=" your neighborhood" login={login} returnTo={window.location.href} providers={providers} />
          <p className="mt-2 text-sm text-gray-600">{SHARE_AGAIN}</p>
        </div>
      )}
      {follow.isError && (
        <p role="alert" className="mt-2 text-gray-900">
          {CANT_SAVE}
        </p>
      )}
    </section>
  )
}

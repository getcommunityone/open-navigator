// Reels (`/reels`): short clips of meeting decisions, one at a time. "For you" is the newest meetings; "Following" the
// places and topics the reader follows. A right swipe is a real follow of the clip's town (#3569), the same one the feed
// lists.
import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { SIGN_IN_PROVIDERS, SignInToFollow } from '../components/FollowTargetButton'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import NeutralLineNote from '../components/NeutralLineNote'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import ReelStage from '../components/reels/ReelStage'
import { useReels } from '../components/reels/useReels'
import { useAuth } from '../contexts/AuthContext'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { followTarget, reportSubscribe } from '../lib/follows'
import { siteAlertsKey } from '../lib/siteAlerts'
import { tracer } from '../instrumentation'
import type { Reel, Swipe } from '../utils/reels'

const SKIPPED_KEY = 'reels-skipped'

/** Skipped clips stay skipped on this device for this visit; nothing is sent anywhere. */
function readSkipped(): string[] {
  try {
    const v = JSON.parse(window.sessionStorage.getItem(SKIPPED_KEY) ?? '[]')
    return Array.isArray(v) ? v.filter((x) => typeof x === 'string') : []
  } catch {
    return []
  }
}

const tab = (on: boolean) =>
  `inline-flex min-h-[44px] items-center px-4 text-[15px] font-bold ${on ? 'border-b-2 border-white text-white' : 'text-stone-400'}`

export default function ReelsPage() {
  useDocumentTitle('Reels')
  const [params] = useSearchParams()
  const followingTab = params.get('tab') === 'following'
  const reader = useReaderFollows()
  const { login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const followed = useMemo(() => new Set(reader.follows.filter((f) => f.target_type === 'place').map((f) => f.target_id)), [reader.follows])
  // A town followed from this tab joins "Following" on the next visit to it, so the clips don't reorder under the reader.
  const [followedHere, setFollowedHere] = useState<string[]>([])
  const sources = useMemo(
    () => reader.follows.filter((f) => (f.target_type === 'place' || f.target_type === 'topic') && !followedHere.includes(f.target_id)),
    [reader.follows, followedHere],
  )

  const [index, setIndex] = useState(0)
  const [skipped, setSkipped] = useState(readSkipped)
  const [playing, setPlaying] = useState(false)
  const [prompt, setPrompt] = useState<string | null>(null)
  const [notice, setNotice] = useState('')

  const { reels, pending, failed, hasMore, loaded, loadMore } = useReels(followingTab ? sources : null)
  const linked = params.get('reel')
  const shown = useMemo(() => {
    const kept = reels.filter((r) => !skipped.includes(r.id))
    // A clip opened from the feed's strip comes first.
    return linked ? [...kept.filter((r) => r.id === linked), ...kept.filter((r) => r.id !== linked)] : kept
  }, [reels, skipped, linked])
  const reel = shown[Math.min(index, shown.length - 1)]

  // Ask for the next page within two clips of the end. A failed page is asked again when the reader moves.
  useEffect(() => {
    if (hasMore && shown.length - 1 - index <= 2) loadMore()
    // loadMore is new on each render; asking follows the reader's place in the list.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasMore, loaded, shown.length, index])
  useEffect(() => {
    setIndex(0)
    setFollowedHere([])
  }, [followingTab])

  const qc = useQueryClient()
  const follow = useMutation({
    mutationFn: (r: Reel) => followTarget('place', r.jurisdictionId!),
    onSuccess: (state, r) => {
      reportSubscribe(state, r.stateCode)
      setNotice(`Following ${r.townName}.${state.weekly_email ? ' Its weekly email is on.' : ''}`)
      qc.invalidateQueries({ queryKey: ['follows'] })
      qc.invalidateQueries({ queryKey: siteAlertsKey })
    },
    onError: () => setNotice('That follow didn’t save. Please try again.'),
  })

  const next = () => setIndex((i) => Math.min(i + 1, Math.max(shown.length - 1, 0)))
  const act = (action: Exclude<Swipe, null>) => {
    if (!reel) return
    tracer.startSpan('reels.action', { attributes: { 'reels.action': action } }).end()
    setNotice('')
    setPrompt(null)
    if (action === 'previous') return setIndex((i) => Math.max(i - 1, 0))
    if (action === 'next') return next()
    if (action === 'skip') {
      const nextSkipped = [...skipped, reel.id]
      setSkipped(nextSkipped)
      try {
        window.sessionStorage.setItem(SKIPPED_KEY, JSON.stringify(nextSkipped))
      } catch {
        // Storage refused: the skip lasts while the page is open.
      }
      return
    }
    // A clip with no town has nothing to follow: a right swipe just moves on.
    if (reel.jurisdictionId && reel.townName) {
      if (!reader.signedIn) return setPrompt(reel.townName)
      if (!followed.has(reel.jurisdictionId)) {
        const id = reel.jurisdictionId
        if (followingTab) setFollowedHere((ids) => [...ids, id])
        follow.mutate(reel)
      }
    }
    next()
  }

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault()
        act(e.key === 'ArrowDown' ? 'next' : 'previous')
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })

  let empty: React.ReactNode = null
  if (!reel) {
    if (pending || (followingTab && reader.pending)) empty = <PanelSkeleton what="the clips" minHeight={320} />
    else if (followingTab && reader.failed) empty = 'Clips could not be loaded right now.'
    else if (followingTab && sources.length === 0) empty = 'Follow a town to fill this tab. Tap the check on a clip under For you.'
    else if (reels.length > 0) empty = 'You skipped every clip here.'
    else if (failed) empty = 'Clips could not be loaded right now.'
    else if (followingTab) empty = 'No clips yet from the towns and topics you follow.'
    else empty = 'No clips to show yet.'
  }

  return (
    <div className="bg-stone-950" data-reels>
      <SiteHeader />
      <AuthErrorBanner />
      <main id="main-content" tabIndex={-1} className="mx-auto flex max-w-md flex-col focus:outline-none" style={{ height: 'calc(100dvh - var(--site-header-h, 56px) - var(--phone-nav-height, 0px))', minHeight: 520 }}>
        <h1 className="sr-only">Reels</h1>
        <nav aria-label="Which clips" className="flex shrink-0 justify-center gap-2">
          <Link to="/reels" className={tab(!followingTab)} aria-current={followingTab ? undefined : 'true'}>For you</Link>
          <Link to="/reels?tab=following" className={tab(followingTab)} aria-current={followingTab ? 'true' : undefined}>Following</Link>
        </nav>
        <p role="status" className="shrink-0 text-center text-sm font-semibold text-teal-300">{notice}</p>
        {prompt && (
          <div className="shrink-0 px-3 pb-2">
            <SignInToFollow who={` ${prompt}`} login={login} returnTo={window.location.href} providers={providers} />
          </div>
        )}
        <div className="min-h-0 flex-1">
          {reel ? (
            <ReelStage key={reel.id} reel={reel} playing={playing} following={followed.has(reel.jurisdictionId ?? '')} onPlay={() => setPlaying(true)} onAction={act} />
          ) : (
            <div className="px-6 py-10 text-center text-stone-200">{empty}</div>
          )}
        </div>
      </main>
      <NeutralLineNote className="bg-stone-950 px-4 py-2 text-center text-[11px] leading-snug text-stone-400" />
    </div>
  )
}

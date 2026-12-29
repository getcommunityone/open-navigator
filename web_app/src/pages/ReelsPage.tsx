// Reels (`/reels`): short clips of meeting decisions, one full card at a time (#5520). "National" is the newest meetings
// everywhere; "My town" is the reader's own town with the places and topics they follow, and reads "My towns" with two or
// more. Follow on a clip, or a right swipe, is a real follow of the clip's town (#3569), the same one the feed lists. Save
// keeps the decision on this device (#5475). `?map=` is the Topic map of the clip's meeting (#5525): a moment chosen there
// plays next, and Prev goes back to the clip the reader was on.
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation as useRouterLocation, useNavigate, useSearchParams } from 'react-router-dom'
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
import { useMyTowns, useOwnTowns } from '../hooks/useMyTowns'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { followTarget, reportSubscribe } from '../lib/follows'
import { siteAlertsKey } from '../lib/siteAlerts'
import { SAVED_PATH } from '../lib/savedDecisions'
import { tracer } from '../instrumentation'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import { emptyReelsText, followStep, myReelSources, nearBlockBanner, parseNearBlockState, playOrder, positionLabel, reelsTabLabel, shownReels, type PickedReel, type Reel, type Swipe } from '../utils/reels'
import { readMapTab, type MapTab } from '../utils/reelMap'

const TopicMap = lazy(() => import('../components/reels/map/TopicMap'))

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
  `inline-flex min-h-[44px] flex-1 items-center justify-center rounded-full px-4 text-[15px] font-bold ${on ? 'bg-[#0f766e] text-white' : 'text-stone-200 hover:bg-[#292524]'}`

export default function ReelsPage() {
  useDocumentTitle('Reels')
  const [params, setParams] = useSearchParams()
  const routerLocation = useRouterLocation()
  const navigate = useNavigate()
  const followingTab = params.get('tab') === 'following'
  const nearBlock = useMemo(
    () => (followingTab ? null : parseNearBlockState(routerLocation.state)),
    [followingTab, routerLocation.state],
  )
  const reader = useReaderFollows()
  // The active town and the one kept with the account (#5524): both are the reader's, as in the menu's My Towns.
  const own = useOwnTowns()
  const { towns } = useMyTowns()
  const { login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  // A town followed on this visit counts at once, before the reader's follows are read again.
  const [justFollowed, setJustFollowed] = useState<string[]>([])
  const followed = useMemo(
    () => new Set([...reader.follows.filter((f) => f.target_type === 'place').map((f) => f.target_id), ...justFollowed]),
    [reader.follows, justFollowed],
  )
  // A town followed from this tab joins it on the next visit, so the clips don't reorder under the reader.
  const [followedHere, setFollowedHere] = useState<string[]>([])
  const sources = useMemo(
    () => myReelSources(own.towns.map((t) => t.id), reader.follows.filter((f) => !followedHere.includes(f.target_id))),
    // The ids themselves: the list is new on each render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [own.towns, reader.follows, followedHere],
  )
  // Counted by the menu's own rule, so the two never disagree.
  const mine = reelsTabLabel(towns.length, sources.filter((s) => s.target_type === 'topic').length)

  const [index, setIndex] = useState(0)
  const [skipped, setSkipped] = useState(readSkipped)
  const [picked, setPicked] = useState<PickedReel[]>([])
  const [playing, setPlaying] = useState(false)
  const [prompt, setPrompt] = useState<string | null>(null)
  const [notice, setNotice] = useState<React.ReactNode>('')

  // My town waits until it knows every town and topic, so the clips never change under a reader who has started watching.
  const waiting = reader.pending || own.pending
  const { reels, total, matchedScope, pending, failed, moreFailed, hasMore, loaded, loadMore } = useReels(
    followingTab ? (waiting ? [] : sources) : null,
    nearBlock,
  )
  const scopeNote = nearBlock ? nearBlockBanner(matchedScope, nearBlock) : null
  const linked = params.get('reel')
  // A clip opened from home's strip comes first, even one skipped earlier.
  const shown = useMemo(() => playOrder(reels, picked, skipped, linked), [reels, picked, skipped, linked])
  const at = Math.min(index, shown.length - 1)
  const reel = shown[at]
  // Counted with the skipped clips in, so the numbers don't jump back when one is skipped.
  const position = reel ? positionLabel(shownReels(reels, [], linked).findIndex((r) => r.id === reel.id) + 1, total) : null

  // Ask for the next page within two clips of the end. A failed page is asked again when the reader moves, and by "next"
  // at the last loaded clip.
  useEffect(() => {
    if (hasMore && shown.length - 1 - index <= 2) loadMore()
    // loadMore is new on each render; asking follows the reader's place in the list.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasMore, loaded, shown.length, index])
  useEffect(() => {
    setIndex(0)
    setFollowedHere([])
    setPicked([])
  }, [followingTab, nearBlock])

  const qc = useQueryClient()
  const follow = useMutation({
    mutationFn: (f: { placeId: string; townName: string; stateCode: string | null }) => followTarget('place', f.placeId),
    onSuccess: (state, f) => {
      reportSubscribe(state, f.stateCode)
      setJustFollowed((ids) => [...ids, f.placeId])
      setNotice(`Following ${f.townName}.${state.weekly_email ? ' Its weekly email is on.' : ''}`)
      qc.invalidateQueries({ queryKey: ['follows'] })
      qc.invalidateQueries({ queryKey: siteAlertsKey })
    },
    onError: () => setNotice('That follow didn’t save. Please try again.'),
  })

  const next = () => {
    if (moreFailed && index >= shown.length - 1) loadMore()
    setIndex((i) => Math.min(i + 1, Math.max(shown.length - 1, 0)))
  }
  const keepSkipped = (ids: string[]) => {
    setSkipped(ids)
    try {
      window.sessionStorage.setItem(SKIPPED_KEY, JSON.stringify(ids))
    } catch {
      // Storage refused: the skip lasts while the page is open.
    }
  }
  const act = (action: Exclude<Swipe, null>, stay = false) => {
    // With every loaded clip skipped there is no clip to act on, but "next" still asks for a failed page again.
    if (!reel) return action === 'next' ? next() : undefined
    tracer.startSpan('reels.action', { attributes: { 'reels.action': action } }).end()
    setNotice('')
    setPrompt(null)
    if (action === 'previous') return setIndex(Math.max(at - 1, 0))
    if (action === 'next') return next()
    if (action === 'skip') {
      keepSkipped([...skipped, reel.id])
      // The skipped card goes, and the control the reader used goes with it: the keyboard starts again at the page.
      document.getElementById('main-content')?.focus({ preventScroll: true })
      return
    }
    const step = followStep(reel, reader.signedIn, followed)
    if (step.kind === 'prompt') return setPrompt(step.townName)
    // A second press while the first follow is on its way sends nothing more.
    if (step.kind === 'follow' && !(follow.isPending && follow.variables?.placeId === step.placeId)) {
      if (followingTab) setFollowedHere((ids) => [...ids, step.placeId])
      follow.mutate({ ...step, stateCode: reel.stateCode })
    }
    // The Follow button keeps the reader on the clip; a right swipe moves on.
    if (!stay) next()
  }
  const mapTab = readMapTab(params.get('map'))
  // The browser's Back closes a map opened here. One opened by its link has no step to go back to.
  const mapOpenedHere = useRef(false)
  const openMap = (to: MapTab) => {
    if (!mapTab) {
      mapOpenedHere.current = true
      tracer.startSpan('reels.action', { attributes: { 'reels.action': `map-${to}` } }).end()
      // The sheet covers the player, so the clip stops.
      setPlaying(false)
    }
    setParams((p) => {
      p.set('map', to)
      return p
    }, { replace: Boolean(mapTab) })
  }
  const closeMap = () => {
    if (mapOpenedHere.current) return navigate(-1)
    setParams((p) => {
      p.delete('map')
      return p
    }, { replace: true })
  }
  const playMoment = (chosen: Reel) => {
    closeMap()
    setNotice('')
    setPrompt(null)
    setPlaying(true)
    if (!reel || chosen.id === reel.id) return
    const nextPicked = [...picked, { reel: chosen, after: reel.id }]
    // A clip skipped earlier comes back: the reader asked for it.
    const nextSkipped = skipped.filter((id) => id !== chosen.id)
    setPicked(nextPicked)
    if (nextSkipped.length < skipped.length) keepSkipped(nextSkipped)
    setIndex(playOrder(reels, nextPicked, nextSkipped, linked).findIndex((r) => r.id === chosen.id))
    // The button that opened the map went with its card: the keyboard starts again at the page.
    document.getElementById('main-content')?.focus({ preventScroll: true })
  }
  const saved = (on: boolean) => {
    setPrompt(null)
    setNotice(
      on ? (
        <>
          Saved on this device. <Link to={SAVED_PATH} className="underline">Saved decisions</Link>
        </>
      ) : (
        'Taken off your saved decisions.'
      ),
    )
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
    empty =
      pending || (followingTab && waiting) ? (
        <PanelSkeleton what="the clips" minHeight={320} />
      ) : (
        <>
          <p>{emptyReelsText({ followingTab, followsFailed: reader.failed || (own.failed && sources.length === 0), sources: sources.length, loaded: reels.length, failed })}</p>
          {/* A phone's header has no town button on this page, so the tab that needs a town offers one. */}
          {followingTab && own.towns.length === 0 && !own.failed && !reader.failed && (
            <button type="button" onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))} className="mt-4 min-h-[44px] rounded-full bg-[#0f766e] px-5 font-semibold text-white hover:bg-[#115e59]">
              Choose your town
            </button>
          )}
        </>
      )
  }

  return (
    <div className="bg-stone-950 md:bg-[#fafaf9] md:pb-6" data-reels>
      <SiteHeader />
      <AuthErrorBanner />
      <main id="main-content" tabIndex={-1} className="mx-auto flex max-w-[465px] flex-col bg-stone-950 focus:outline-none md:rounded-b-2xl" style={{ height: 'calc(100dvh - var(--site-header-h, 56px) - var(--phone-nav-height, 0px))', minHeight: 440 }}>
        <h1 className="sr-only">Reels</h1>
        <nav aria-label="Which clips" className="flex shrink-0 gap-2 px-3 py-1.5">
          <Link to="/reels?tab=following" className={tab(followingTab)} aria-current={followingTab ? 'true' : undefined}>{mine}</Link>
          <Link to="/reels" state={null} className={tab(!followingTab && !nearBlock)} aria-current={!followingTab && !nearBlock ? 'true' : undefined}>National</Link>
        </nav>
        {scopeNote && (
          <p role="status" className="shrink-0 px-3 pb-1 text-center text-xs text-stone-300">
            {scopeNote}{' '}
            <Link to="/reels" state={null} className="font-semibold text-teal-300 underline">
              Show all
            </Link>
          </p>
        )}
        <p role="status" className="shrink-0 text-center text-sm font-semibold text-teal-300">{notice}</p>
        {prompt && (
          <div className="shrink-0 px-3 pb-2">
            <SignInToFollow who={` ${prompt}`} login={login} returnTo={window.location.href} providers={providers} />
          </div>
        )}
        <div className="min-h-0 flex-1">
          {reel ? (
            <ReelStage key={reel.id} reel={reel} playing={playing} following={reader.signedIn && followed.has(reel.jurisdictionId ?? '')} position={position} canPrevious={at > 0} canNext={at < shown.length - 1 || hasMore || moreFailed} onPlay={() => setPlaying(true)} onAction={act} onSaved={saved} onMap={openMap} />
          ) : (
            <div className="px-6 py-10 text-center text-stone-200">{empty}</div>
          )}
        </div>
      </main>
      {mapTab && reel && (
        <Suspense fallback={null}>
          <TopicMap reel={reel} tab={mapTab} onTab={openMap} onClose={closeMap} onPlay={playMoment} />
        </Suspense>
      )}
      <footer>
        <NeutralLineNote className="bg-stone-950 px-4 py-2 text-center text-[11px] leading-snug text-stone-400 md:mx-auto md:max-w-[465px] md:bg-transparent md:text-stone-600" />
      </footer>
    </div>
  )
}

// Reels (`/reels`): short clips of meeting decisions, one full card at a time (#5520). The reader's own list
// (`?tab=following`) is their town with the places and topics they follow; `?tab=national` is the newest meetings
// everywhere. With no `tab` the page opens on the reader's own list when they have one, else on everyone's; an empty one
// shows everyone's and says so (#5637). A reader with a town has no tabs: the words name the town ("My towns" with two or
// more), and everyone's list is reached from the search, reads "Everywhere" and has a way back. A reader with no town has
// the "My town" (or "My topics") and "National" tabs. A signed-in reader has "My block" (#6101), and with an area saved
// the plain address opens on it (#6103). Follow, in Details, is a real follow of the clip's
// town (#3569), the same one the feed lists. Save keeps the decision on this device (#5475). `?map=` is the Topic map of the
// clip's meeting (#5525): a moment chosen there plays next, and Prev goes back to the clip the reader was on. One choice at
// a time (#5589: `?theme=`, `?place=`, `?state=`, `?meeting=` or `?q=`) takes the tabs' place until the reader clears it,
// and each list keeps the clip they were on. From 1,024 px the whole meeting is beside the clip, on a dark page (#5590);
// below that the page is the card alone.
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation as useRouterLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { SIGN_IN_PROVIDERS, SignInToFollow } from '../components/FollowTargetButton'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import NeutralLineNote from '../components/NeutralLineNote'
import Notice from '../components/Notice'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import MeetingPanel from '../components/reels/MeetingPanel'
import ReelPager, { REELS_ARROWS } from '../components/reels/ReelPager'
import ReelFilterBar from '../components/reels/ReelFilterBar'
import ReelSearch, { NoClips } from '../components/reels/ReelSearch'
import ReelsEnd from '../components/reels/ReelsEnd'
import ReelStage from '../components/reels/ReelStage'
import { useMeetingMap } from '../components/reels/useMeetingMap'
import { clipsOfMeeting, meetingStep, numbered } from '../utils/meetingTrack'
import { useGoneVideos, videosAhead, withoutGone } from '../components/reels/missingStill'
import { ReelSlide, type ReelMotion } from '../components/reels/ReelSwipe'
import { pageScrolls } from '../components/reels/useCardSwipe'
import { DARK_LOADING } from '../components/reels/map/mapColors'
import { clipsOf, useLinkedReel, useReels } from '../components/reels/useReels'
import { useReelsOverview } from '../components/reels/map/useReelsOverview'
import BlockLevels from '../components/reels/BlockLevels'
import TownPills from '../components/reels/TownPills'
import { useAuth } from '../contexts/AuthContext'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { useMyTowns, useOwnTowns } from '../hooks/useMyTowns'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { fetchMyFollows, followKeys, pressFollow } from '../lib/follows'
import { clearNotice, showNotice } from '../lib/notice'
import { tracer } from '../instrumentation'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import { useMyNeighborhood } from '../lib/myNeighborhood'
import { BLOCK_HREF } from '../utils/feed'
import { emptyReelsText, followStep, landingAt, myReelSources, levelButtons, MY_TOWNS_REELS, nearBlockBanner, nextMeetingAt, otherSideOf, ownEmptyNote, ownScopeWords, parseNearBlockState, playOrder, positionLabel, previousMeetingAt, REELS_WIDE, reelPlaces, reelsTabLabel, savedNearBlock, shownReels, startsOnBlock, type NearBlockFilter, type Reel, type Swipe } from '../utils/reels'
import { choiceKey, choiceLabel, choiceParams, LIST_START, placeIn, readChoice, reelKey, type ListPlace, type ReelChoice } from '../utils/reelChoice'
import { clipsHeld, readMapTab, type MapTab } from '../utils/reelMap'
import { fetchReels, type ReelLevel } from '../api/reels'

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

/** The button that opens the search: the magnifier beside the tabs, or "Search" on the bar. */
const SEARCH_BUTTON = 'reels-search-button'
/** The button on the bar that opens where another choice is made. A meeting is chosen in its own map, on the card. */
const CHANGE: Partial<Record<ReelChoice['kind'], string>> = { theme: 'Topics', topic: 'Search', place: 'Map', state: 'Map', q: 'Search' }

/** What a step in the browser's history carries: the search is open, and the list a choice was made from. */
interface ReelsState {
  search?: boolean
  from?: string
  nearBlock?: NearBlockFilter
  /** The clip pressed on Home's strip. */
  opened?: Reel
}

const tab = (on: boolean) =>
  `inline-flex min-h-[44px] flex-1 items-center justify-center whitespace-nowrap rounded-full px-2 text-[15px] font-bold ${on ? 'bg-[#0f766e] text-white' : 'text-stone-200 hover:bg-[#292524]'}`

export default function ReelsPage() {
  const [params, setParams] = useSearchParams()
  const routerLocation = useRouterLocation()
  const navigate = useNavigate()
  const { search: searching = false, from = '/reels' } = (routerLocation.state ?? {}) as ReelsState
  const choice = readChoice(params)
  const tabParam = params.get('tab')
  const askedMine = !choice && tabParam === 'following'
  // The reader's block comes from /near-home in the history step alone, never the address (#5580). Each step made here hands
  // it on, so the map, the search and Clear come back to the same clips.
  const reader = useReaderFollows()
  const handedOver = useMemo(() => parseNearBlockState(routerLocation.state, reader.signedIn), [routerLocation.state, reader.signedIn])
  // The active town and the one kept with the account (#5524): both are the reader's, as in the menu's My Towns.
  const own = useOwnTowns()
  const { towns } = useMyTowns()
  const { login, user } = useAuth()
  // The neighborhood saved with the account (#5624): it goes to the list in the history step alone, never the address.
  const area = useMyNeighborhood(user?.id, 'none')
  const savedBlock = useMemo(() => savedNearBlock(area.data), [area.data])
  // Signed in, plain Reels is My block's, as plain Home is (#6103). While the saved area is read nothing plays, so the towns'
  // clips never come first; with none saved, or when it can't be read, it is the towns'.
  const plain = !handedOver && startsOnBlock({
    signedIn: Boolean(user), choice: choice !== null, tab: tabParam, clip: params.has('reel') || Boolean((routerLocation.state as ReelsState | null)?.opened),
  })
  const areaPending = plain && area.isPending
  const nearHome = handedOver ?? (plain ? savedBlock : null)
  const nearBlock = choice || tabParam ? null : nearHome
  const kept: ReelsState = nearHome ? { from, nearBlock: nearHome } : { from }
  const myTowns = savedBlock ? MY_TOWNS_REELS : '/reels'
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  // A town followed from this tab joins it on the next visit, so the clips don't reorder under the reader.
  const [followedHere, setFollowedHere] = useState<string[]>([])
  const sources = useMemo(
    () => myReelSources(own.towns.map((t) => t.id), reader.follows.filter((f) => !followedHere.includes(f.target_id))),
    // The ids themselves: the list is new on each render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [own.towns, reader.follows, followedHere],
  )
  // The tab of a reader with no town: their town to choose, or the topics they follow.
  const mine = reelsTabLabel(towns.length, sources.filter((s) => s.target_type === 'topic').length)

  const [skipped, setSkipped] = useState(readSkipped)
  // YouTube videos that were removed or made private (#5785): their clips leave quietly, never counted as skipped.
  const [gone, setGone] = useState<readonly string[]>([])
  const [prompt, setPrompt] = useState<{ placeId: string; townName: string } | null>(null)

  // My town waits until it knows every town and topic, so the clips never change under a reader who has started watching.
  const waiting = reader.pending || own.pending || areaPending
  // With no `tab`, the reader's own list when they have one. Clips near their block come first.
  const byDefault = !choice && !askedMine && tabParam !== 'national' && !nearHome && (waiting || sources.length > 0)
  const mineAsked = askedMine || byDefault
  const { reels: listed, total, matchedScope, levels, pending: listPending, failed, moreFailed, hasMore, loaded, loadMore, fellBack } = useReels(
    mineAsked ? (waiting ? [] : sources) : null,
    choice,
    nearBlock,
    byDefault && !waiting,
  )
  const followingTab = mineAsked && !fellBack
  const linked = params.get('reel')
  // A clip pressed on Home's strip can be past the list's first page: it is here at once, and only once. A copied address
  // names its clip too, and that one is asked for (#5998). Nothing plays before it is known, so no other clip comes first.
  const [opened] = useState(() => (routerLocation.state as ReelsState | null)?.opened ?? null)
  const missing = !choice && !nearBlock && linked && !listed.some((r) => r.id === linked) ? linked : null
  const inHand = opened && opened.id === missing ? opened : null
  const asked = useLinkedReel(inHand ? null : missing)
  const pressed = inHand ?? asked.reel
  const pending = listPending || asked.pending
  const all = useMemo(() => (asked.pending ? [] : pressed ? [pressed, ...listed] : listed), [asked.pending, pressed, listed])
  const reels = useMemo(() => withoutGone(all, gone), [all, gone])
  // The list's size without them, so the last clip is "11 of 11" and the end card counts what was shown.
  const totalLeft = total == null ? null : total - (all.length - reels.length)

  // Each list keeps the clip the reader was on while the page is open, so leaving a choice returns to it.
  // Another town picked in the header is another list.
  const listKey = choice ? choiceKey(choice) : followingTab ? `following:${own.towns.map((t) => t.id)}` : nearBlock ? `near:${nearBlock.block ?? nearBlock.blockGroup}:${nearBlock.level ?? ''}` : 'national'
  const [places, setPlaces] = useState<Record<string, ListPlace>>({})
  const place = places[listKey] ?? LIST_START
  const keep = (next: Partial<ListPlace>, key = listKey) => setPlaces((all) => ({ ...all, [key]: { ...(all[key] ?? LIST_START), ...next } }))
  // The two tabs play on from one to the other; a choice plays only while it is on.
  const playKey = choice ? listKey : 'tabs'
  const [playingIn, setPlayingIn] = useState<string | null>(null)
  const playing = playingIn === playKey
  const scopeNote = nearBlock ? nearBlockBanner(matchedScope, total, nearBlock) : null
  // A reader with a town, by the menu's rule, has words where the tabs are (#5637). The words name what the list holds: a
  // town followed on this page joins it later.
  const townReader = towns.length > 0
  const listedPlaces = reelPlaces(own.towns, reader.follows.filter((f) => !followedHere.includes(f.target_id)))
  // Two or more: a pill for each and one for all of them (#5710). One of theirs chosen keeps the pills, with its own pressed.
  // Signed in, "My block" is the first pill (#5624, #6101), so one town is enough.
  const ownChoice = choice?.kind === 'place' ? listedPlaces.find((p) => p.id === choice.value) : undefined
  const pills = townReader && !waiting && listedPlaces.length > (reader.signedIn ? 0 : 1) && (ownChoice !== undefined || (!choice && (followingTab || nearBlock !== null)))
  const counted = pills && ownChoice ? [ownChoice.id] : listedPlaces.map((p) => p.id)
  const counting = townReader && !waiting && !nearBlock && counted.length > 0 && (pills || (!choice && followingTab))
  const { data: held, isPlaceholderData: heldBefore } = useReelsOverview(null, undefined, counted, counting)
  const listedTopics = sources.filter((s) => s.target_type === 'topic').length
  // A town we hold no record of has no list to ask for.
  const noRecord = townReader && !waiting && !choice && !tabParam && !nearHome && sources.length === 0 && followedHere.length === 0
  const emptyNote = fellBack
    ? ownEmptyNote(listedPlaces, listedTopics, townReader)
    : noRecord
      ? `${own.failed ? `Clips for ${towns[0]!.label} could not be loaded right now.` : `No clips from ${towns[0]!.label} yet.`} These are from everywhere.`
      : null
  const scopeWords = !townReader ? null : followingTab ? ownScopeWords(listedPlaces, listedTopics, towns[0]!.label) : nearBlock ? 'Near you' : 'Everywhere'
  // No way back from the list that stands in for an empty or unread one: it would only open itself.
  const backTo = !townReader || followingTab || fellBack || noRecord ? null : towns.length > 1 ? 'my towns' : towns[0]!.name
  // A clip opened from home's strip comes first, even one skipped earlier.
  const shown = useMemo(() => withoutGone(playOrder(reels, place.picked, skipped, linked), gone), [reels, place.picked, skipped, linked, gone])
  // A chosen list says when it is over; a tab stays on its last clip.
  const hasEnd = Boolean(choice) && !pending && !hasMore && !moreFailed
  const at = placeIn(shown, place, hasEnd)
  const reel = shown[at]
  // Said on the first clip alone: by the next one the reader has moved on.
  const lostNote = asked.lost === null || at > 0 ? null : asked.lost === 'gone' ? 'The clip in this link is no longer here. These are other clips.' : 'The clip in this link could not be loaded right now. These are other clips.'
  // Taking out the clip on the card leaves the reader's place where it was, so the next clip fills it.
  useGoneVideos(videosAhead(shown, at), (id) => setGone((ids) => (ids.includes(id) ? ids : [...ids, id])))
  // A follow, or its Undo, counts at once: the button follows the server's last answer before the reader's list is read again.
  const townId = reel?.jurisdictionId ?? ''
  const follows = useQuery({
    queryKey: followKeys.mine('place', townId),
    queryFn: async () => (await fetchMyFollows('place', townId)).length > 0,
    enabled: false,
  }).data
  const followed = useMemo(() => {
    const ids = new Set(reader.follows.filter((f) => f.target_type === 'place').map((f) => f.target_id))
    if (follows) ids.add(townId)
    if (follows === false) ids.delete(townId)
    return ids
  }, [reader.follows, follows, townId])
  const ended = !reel && shown.length > 0
  // The clip the maps open from: at the end of a list, its last.
  const near = reel ?? shown[shown.length - 1]
  // Counted with the skipped clips in, so the numbers don't jump back when one is skipped.
  const position = reel ? positionLabel(shownReels(reels, [], linked).findIndex((r) => r.id === reel.id) + 1, totalLeft) : null

  // Sideways, Prev and Next go through a meeting's clips; up and down go from meeting to meeting (owner, 2026-12-31). A
  // clip's end does what Next does.
  const meetingClips = useMeetingMap(reel?.meetingId ?? null).data
  const moments = useMemo(() => withoutGone(numbered(meetingClips?.moments ?? []).map((m) => m.reel), gone), [meetingClips, gone])
  // A topic, a search or "Near you" is a filter, and so is a reader's own list with topics they follow: there only the list's
  // own clips of the meeting, so the words over it stay true.
  const walksMeeting = !nearBlock && !(followingTab && listedTopics > 0) && (!choice || choice.kind === 'place' || choice.kind === 'state' || choice.kind === 'meeting')
  const ofMeeting = clipsOfMeeting(shown, moments, reel?.meetingId, walksMeeting)
  // One side of a decision is followed by the other (owner, 2027-01-01, #6095), then by another meeting.
  const pairId = reel?.pairId ?? null
  const pair = useQuery({
    queryKey: ['reels', 'pair', pairId],
    queryFn: () => fetchReels({ kinds: ['side'], pair: pairId! }),
    enabled: pairId !== null,
    staleTime: 10 * 60_000,
  }).data
  const otherSide = otherSideOf(reel, withoutGone(clipsOf(pair), gone), shown[at - 1], skipped)
  const nextHere = otherSide ?? (reel && !pairId ? meetingStep(ofMeeting, reel, 1, skipped) : null)
  const previousHere = reel ? meetingStep(ofMeeting, reel, -1, skipped) : null
  // Where the reader was in each meeting they went up or down from, so coming back lands there.
  const [wasAt, setWasAt] = useState<Record<number, string>>({})
  const nextMeetingIndex = landingAt(shown, at, nextMeetingAt(shown, at), wasAt)
  const previousMeetingIndex = landingAt(shown, at, previousMeetingAt(shown, at), wasAt)
  const clipOfNextMeeting = shown[nextMeetingIndex >= 0 ? nextMeetingIndex : at + 1]
  const clipOfPreviousMeeting = previousMeetingIndex >= 0 ? shown[previousMeetingIndex] : undefined
  const nextClip = nextHere ?? clipOfNextMeeting
  const upNext = reel && nextClip ? { reel: nextClip, inMeeting: nextHere !== null, otherSide: otherSide !== null } : null
  // The next clip can be further on than the ones looked at above, so it is looked at too (#5785).
  useGoneVideos(nextClip ? videosAhead([nextClip], 0) : [], (id) => setGone((ids) => (ids.includes(id) ? ids : [...ids, id])))
  const [motion, setMotion] = useState<ReelMotion>()
  // What the reader has been on in this list, for the way back: by what was watched, not by the list's order (#5900).
  const [seen, setSeen] = useState<{ list: string; on: Reel | null; trail: Reel[]; going: string | null }>({ list: listKey, on: null, trail: [], going: null })
  if (seen.list !== listKey) setSeen({ list: listKey, on: reel ?? null, trail: [], going: null })
  else if (reel && seen.on?.id !== reel.id) {
    const trail = seen.going === reel.id ? withoutGone(seen.trail, gone).slice(0, -1) : seen.on ? [...seen.trail, seen.on].slice(-20) : seen.trail
    setSeen({ list: listKey, on: reel, trail, going: null })
  }
  const wayBack = withoutGone(seen.trail, gone)
  const last = reel ? wayBack[wayBack.length - 1] : undefined

  // Ask for the next page within two clips of the end. A failed page is asked again when the reader moves, and by "next"
  // at the last loaded clip.
  useEffect(() => {
    if (hasMore && !asked.pending && shown.length - 1 - at <= 2) loadMore()
    // loadMore is new on each render; asking follows the reader's place in the list.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasMore, loaded, shown.length, at, asked.pending])
  useEffect(() => {
    setFollowedHere([])
  }, [followingTab])

  const label = choice && choiceLabel(choice, reels[0])
  // Words and a topic are chosen in the search; the others in the Topic map.
  const bySearch = choice?.kind === 'q' || choice?.kind === 'topic'
  useDocumentTitle(label?.name ? `Reels: ${label.name}` : 'Reels')

  const qc = useQueryClient()
  const follow = useMutation({
    mutationFn: (f: { placeId: string; townName: string; stateCode: string | null }) =>
      pressFollow(qc, { type: 'place', id: f.placeId, name: f.townName, stateCode: f.stateCode }),
    onError: () => showNotice({ text: 'That follow didn’t save. Please try again.' }),
  })

  const move = (to: number) => keep({ index: to, id: shown[to]?.id ?? null })
  const next = () => {
    if (moreFailed && at >= shown.length - 1) loadMore()
    const to = Math.min(at + 1, hasEnd ? shown.length : Math.max(shown.length - 1, 0))
    move(to)
    // The card goes at the end of a list, and the control the reader used with it.
    if (to === shown.length) document.getElementById('main-content')?.focus({ preventScroll: true })
  }
  const leaveMeeting = () => {
    const meeting = reel?.meetingId
    if (meeting != null) setWasAt((all) => ({ ...all, [meeting]: reel!.id }))
  }
  const nextMeeting = () => {
    leaveMeeting()
    return nextMeetingIndex >= 0 ? move(nextMeetingIndex) : next()
  }
  const previousMeeting = () => {
    // With none before, nothing moves: the clip behind is this meeting's own, and going to it went round in a circle.
    if (previousMeetingIndex < 0) return
    leaveMeeting()
    move(previousMeetingIndex)
  }
  /** The clip before or after: the meeting's own, put right after this one unless it is beside it; else the next meeting. */
  const stepClip = (way: 1 | -1) => {
    const here = way > 0 ? nextHere : previousHere
    if (!here) return way > 0 ? nextMeeting() : previousMeeting()
    const to = shown.findIndex((r) => r.id === here.id)
    if (to === at + way) return move(to)
    if (near) keep({ index: at + 1, id: here.id, picked: [...place.picked, { reel: here, after: near.id }] })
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
    if (!reel) {
      if (ended && (action === 'previous' || action === 'previousMeeting')) move(shown.length - 1)
      return (action === 'next' || action === 'nextMeeting') && !ended ? next() : undefined
    }
    tracer.startSpan('reels.action', { attributes: { 'reels.action': action } }).end()
    clearNotice()
    setPrompt(null)
    setMotion(({ next: 'left', previous: 'right', nextMeeting: 'up', previousMeeting: 'down', follow: 'up', skip: 'up' } as const)[action])
    if (action === 'previous') return stepClip(-1)
    if (action === 'next') return stepClip(1)
    if (action === 'previousMeeting') return previousMeeting()
    if (action === 'nextMeeting') return nextMeeting()
    if (action === 'skip') {
      // The next clip takes its number in the list.
      keep({ index: at, id: null })
      keepSkipped([...skipped, reel.id])
      // The skipped card goes, and the control the reader used goes with it: the keyboard starts again at the page.
      document.getElementById('main-content')?.focus({ preventScroll: true })
      return
    }
    const step = followStep(reel, reader.signedIn, followed)
    if (step.kind === 'prompt') return setPrompt(step)
    // A second press while the first follow is on its way sends nothing more.
    if (step.kind === 'follow' && !(follow.isPending && follow.variables?.placeId === step.placeId)) {
      // Also on National: a first follow must not turn the page into the reader's own list under them.
      setFollowedHere((ids) => [...ids, step.placeId])
      follow.mutate({ ...step, stateCode: reel.stateCode })
    }
    // The Follow button keeps the reader on the clip.
    if (!stay) next()
  }
  const mapTab = readMapTab(params.get('map'))
  // The browser's Back closes a map opened here. One opened by its link has no step to go back to.
  const mapOpenedHere = useRef(false)
  // A map opened by its link, with a topic chosen, is about that topic in every meeting.
  const [mapOnAll, setMapOnAll] = useState(() => mapTab !== null && choice?.kind === 'theme')
  const openMap = (to: MapTab, onAll = false) => {
    if (!mapTab) {
      mapOpenedHere.current = true
      // A topic chosen carries into the map: it opens on every meeting's clips about it.
      setMapOnAll(onAll || (to === 'map' && choice?.kind === 'theme'))
      tracer.startSpan('reels.action', { attributes: { 'reels.action': `map-${to}` } }).end()
      // The sheet covers the player, so the clip stops.
      setPlayingIn(null)
    }
    setParams((p) => {
      p.set('map', to)
      return p
    }, { replace: Boolean(mapTab), state: kept })
  }
  const closeMap = () => {
    if (mapOpenedHere.current) return navigate(-1)
    setParams((p) => {
      p.delete('map')
      return p
    }, { replace: true, state: kept })
  }
  const unskip = (id: string) => {
    if (skipped.includes(id)) keepSkipped(skipped.filter((x) => x !== id))
  }
  /** Plays a moment right after the clip on screen, so Prev goes back to that one. */
  const playNext = (chosen: Reel) => {
    clearNotice()
    setPrompt(null)
    setMotion(undefined)
    setPlayingIn(playKey)
    if (!near) return
    if (chosen.id === near.id) return move(shown.indexOf(near))
    const nextPicked = [...place.picked, { reel: chosen, after: near.id }]
    // A clip skipped earlier comes back: the reader asked for it.
    unskip(chosen.id)
    keep({ index: at + 1, id: chosen.id, picked: nextPicked })
  }
  /** A clip further down the list: it plays in its own place there, so nothing in the list moves. */
  const playListed = (chosen: Reel) => {
    clearNotice()
    setPrompt(null)
    setPlayingIn(playKey)
    move(shown.findIndex((r) => r.id === chosen.id))
  }
  /** From Details or the map: the button that opened it goes with its card, so the keyboard starts again at the page. */
  const playMoment = (chosen: Reel) => {
    playNext(chosen)
    if (chosen.id !== near?.id) document.getElementById('main-content')?.focus({ preventScroll: true })
  }
  const playFromMap = (chosen: Reel) => {
    closeMap()
    playMoment(chosen)
  }
  /** A clip's end, or "Play next" there. Pressed, the button goes with its card, so the keyboard starts again at the page. */
  const playUpNext = (pressed: boolean) => {
    if (!upNext) return
    tracer.startSpan('reels.action', { attributes: { 'reels.action': pressed ? 'up-next' : 'auto-next' } }).end()
    clearNotice()
    setPrompt(null)
    setMotion('left')
    stepClip(1)
    if (pressed) document.getElementById('main-content')?.focus({ preventScroll: true })
  }

  /** The address of the tab the reader is on, or was on when they made the choice. */
  const tabAddress = () => {
    if (choice) return from
    const here = new URLSearchParams(params)
    here.delete('map')
    return here.size > 0 ? `/reels?${here}` : '/reels'
  }
  /** Back to the clip the reader was on before this one. */
  const goBack = () => {
    if (!last || !near) return
    tracer.startSpan('reels.action', { attributes: { 'reels.action': 'back' } }).end()
    clearNotice()
    setPrompt(null)
    setMotion('right')
    setSeen((s) => ({ ...s, going: last.id }))
    const to = shown.findIndex((r) => r.id === last.id)
    if (to >= 0) return move(to)
    // Skipped since, or no longer in the list: it comes back right after this one.
    unskip(last.id)
    keep({ index: at + 1, id: last.id, picked: [...place.picked, { reel: last, after: near.id }] })
  }

  /** Plays a chosen list, from its first clip or from one the reader pressed. A null choice is the main feed. */
  const choose = (to: ReelChoice | null, start = 0, first?: Reel) => {
    tracer.startSpan('reels.action', { attributes: { 'reels.action': `choose-${to?.kind ?? (townReader ? 'everywhere' : 'national')}` } }).end()
    const key = to ? choiceKey(to) : 'national'
    if (first) unskip(first.id)
    keep({ index: start, id: first?.id ?? null, picked: [] }, key)
    clearNotice()
    setPrompt(null)
    setPlayingIn(to ? key : 'tabs')
    // The map or the search was a step of its own: the choice takes its place, so Back goes to the clips the reader left.
    const overlay = searching || (mapTab !== null && mapOpenedHere.current)
    navigate(to ? `/reels?${choiceParams(to)}` : '/reels?tab=national', { replace: overlay, state: to ? { ...kept, from: tabAddress() } : null })
    document.getElementById('main-content')?.focus({ preventScroll: true })
  }
  /** A pill: one of the reader's towns, or all of them. */
  const pickTown = (id: string | null) => {
    clearNotice()
    setPrompt(null)
    setPlayingIn(null)
    setFollowedHere([])
    navigate(id ? `/reels?${choiceParams({ kind: 'place', value: id })}` : myTowns, { state: id ? { from: myTowns } : null })
  }
  const pickBlock = () => {
    clearNotice()
    setPrompt(null)
    setPlayingIn(null)
    // With no neighborhood saved, Home's My block says how to choose one. The town is the neighborhood's own, as on Home.
    if (!savedBlock) return navigate(BLOCK_HREF)
    navigate('/reels', { state: { nearBlock: savedBlock } })
  }
  const pickLevel = (level: ReelLevel) => {
    setPlayingIn(null)
    navigate('/reels', { replace: true, state: { from, nearBlock: { ...nearHome, level } } })
  }
  const clear = () => {
    clearNotice()
    setPrompt(null)
    setPlayingIn(null)
    navigate(from, { state: nearHome && { nearBlock: nearHome } })
    document.getElementById('main-content')?.focus({ preventScroll: true })
  }
  // The search is a step in the browser's history too, so a phone's Back closes it.
  const openSearch = () => {
    setPlayingIn(null)
    clearNotice()
    setPrompt(null)
    navigate(`/reels${routerLocation.search}`, { state: { ...kept, search: true } })
  }
  const closeSearch = () => navigate(-1)
  // Closed there or with the browser's Back, the field goes: the keyboard returns to the button that opened the search.
  const wasSearching = useRef(searching)
  useEffect(() => {
    if (wasSearching.current && !searching && document.activeElement === document.body) document.getElementById(SEARCH_BUTTON)?.focus()
    wasSearching.current = searching
  }, [searching])

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const does = searching ? null : reelKey(e, pageScrolls())
      if (does === 'next' || does === 'previous' || does === 'nextMeeting' || does === 'previousMeeting') {
        e.preventDefault()
        act(does)
      } else if (does === 'map' && near) openMap('map')
      else if (does === 'play' && reel && !playing) {
        e.preventDefault()
        setPlayingIn(playKey)
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })

  // The panel's place is kept while the clips load, so the card doesn't move when they come. The search and the end of a list
  // are about no one meeting, so there the page is the one column.
  const wide = useMediaQuery(REELS_WIDE)
  const beside = wide && !searching && (reel !== undefined || pending)
  const arrows = useMediaQuery(REELS_ARROWS) && !searching && (reel !== undefined || ended)
  const canPrevious = reel ? previousMeetingIndex >= 0 : at > 0
  const canNext = at < shown.length - 1 || hasMore || moreFailed || hasEnd

  let empty: React.ReactNode = null
  if (!reel && !ended) {
    empty =
      pending || (mineAsked && waiting) ? (
        <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={320} />
      ) : choice?.kind === 'q' && total === 0 ? (
        <NoClips words={choice.value} />
      ) : (
        <>
          {/* A reader with a town is never asked to choose one: with no record of it there is nothing to list. */}
          <p>{followingTab && townReader && sources.length === 0 && !own.failed && !reader.failed ? `No clips from ${towns[0]!.label} yet.` : emptyReelsText({ followingTab, followsFailed: reader.failed || (own.failed && sources.length === 0), sources: sources.length, loaded: reels.length, failed })}</p>
          {/* A phone's header has no town button on this page, so the tab that needs a town offers one. */}
          {followingTab && !townReader && own.towns.length === 0 && !own.failed && !reader.failed && (
            <button type="button" onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))} className="mt-4 min-h-[44px] rounded-full bg-[#0f766e] px-5 font-semibold text-white hover:bg-[#115e59]">
              Choose your town
            </button>
          )}
        </>
      )
  }

  return (
    <div className="bg-stone-950 md:bg-[#fafaf9] md:pb-6 lg:min-h-[100dvh] lg:bg-stone-950 lg:pb-0" data-reels>
      <SiteHeader />
      <AuthErrorBanner />
      {/* On a computer the neutral line under the card is in view too, unless the window is so short that the card needs its room. */}
      <main id="main-content" tabIndex={-1} className="mx-auto flex h-[calc(100dvh-var(--site-header-h,56px)-var(--phone-nav-height,0px))] min-h-[440px] max-w-[465px] focus:outline-none lg:[@media(min-height:641px)]:h-[calc(100dvh-var(--site-header-h,56px)-36px)] lg:max-w-[1240px] lg:justify-center lg:gap-10 lg:px-6">
        <h1 className="sr-only">Reels</h1>
        {/* The box to sign in takes the card's room: on a short screen the two scroll together, so no button is out of reach. */}
        <div className={`flex min-w-0 flex-1 flex-col bg-stone-950 md:rounded-b-2xl ${searching ? '' : 'lg:max-w-[400px] xl:max-w-[440px]'} ${prompt ? 'overflow-y-auto' : ''}`} data-testid="reel-column">
          {searching ? (
            <ReelSearch start={choice?.kind === 'q' ? choice.value : ''} on={choice?.kind === 'topic' || ownChoice ? choice! : undefined} currentId={near?.id ?? ''} onPlay={choose} onClose={closeSearch} towns={listedPlaces} wholeCountry={townReader} />
          ) : (
            <>
              {choice && label && !pills ? (
                <ReelFilterBar
                  {...label}
                  total={total}
                  change={bySearch || near ? CHANGE[choice.kind] : null}
                  changeId={bySearch ? SEARCH_BUTTON : undefined}
                  onChange={() => (bySearch ? openSearch() : openMap(choice.kind === 'theme' ? 'topics' : 'map', true))}
                  onClear={clear}
                />
              ) : (
                <nav aria-label="Which clips" className="flex shrink-0 items-center gap-2 px-3 py-1.5">
                  {/* Held empty until the reader's towns are read, so a tab never shows to a reader who has one. */}
                  {waiting ? (
                    <span className="flex-1" />
                  ) : pills ? (
                    <TownPills places={listedPlaces} picked={nearBlock ? undefined : ownChoice?.id ?? (listedPlaces.length > 1 || listedTopics > 0 ? null : listedPlaces[0]!.id)} topics={listedTopics > 0} onPick={pickTown} block={reader.signedIn ? { on: nearBlock !== null, onPick: pickBlock } : undefined} className="flex-1" />
                  ) : scopeWords ? (
                    <>
                      {/* With no way back to their town's pills, My block stands here: a town with no clips yet, say. */}
                      {reader.signedIn && !backTo && !nearBlock && <button type="button" onClick={pickBlock} className={tab(false)}>My block</button>}
                      <p role="status" data-testid="reels-scope" className="m-0 min-w-0 flex-1 px-2 text-[15px] font-bold leading-tight text-white">{scopeWords}</p>
                      {backTo && (
                        <Link to={myTowns} state={null} onClick={() => setFollowedHere([])} className="inline-flex min-h-[44px] shrink-0 items-center px-1 text-sm font-bold text-teal-300 underline underline-offset-4">
                          Back to {backTo}
                        </Link>
                      )}
                    </>
                  ) : (
                    <>
                      {/* Signed in, with or without a town (owner, 2026-12-31 and 2027-01-02, #6101). */}
                      {reader.signedIn && <button type="button" onClick={pickBlock} className={tab(nearBlock !== null)} aria-current={nearBlock ? 'true' : undefined}>My block</button>}
                      <Link to="/reels?tab=following" className={tab(followingTab)} aria-current={followingTab ? 'true' : undefined}>{mine}</Link>
                      <Link to="/reels?tab=national" state={null} className={tab(!followingTab && !nearBlock)} aria-current={!followingTab && !nearBlock ? 'true' : undefined}>National</Link>
                    </>
                  )}
                  <button type="button" id={SEARCH_BUTTON} onClick={openSearch} aria-label="Search reels" className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-white hover:bg-[#292524]">
                    <Search size={22} aria-hidden="true" />
                  </button>
                </nav>
              )}
              {/* Its line is kept while it loads, so the card under it doesn't move. */}
              {counting && !emptyNote && (
                <p data-testid="reels-held" className="m-0 min-h-[24px] shrink-0 px-5 pb-1 text-[13px] text-stone-300">{held && !heldBefore && held.total > 0 && clipsHeld(held)}</p>
              )}
              {lostNote && reel && (
                <p role="status" data-testid="reels-lost" className="shrink-0 px-3 pb-1 text-center text-[13px] text-stone-200">{lostNote}</p>
              )}
              {emptyNote && (
                <p role="status" className="shrink-0 px-3 pb-1 text-center text-xs text-stone-300">{emptyNote}</p>
              )}
              {nearBlock && <BlockLevels levels={levelButtons(levels, matchedScope, nearBlock.placeName)} onPick={pickLevel} />}
              {/* What our maps hold there (#5864), also with no clip near them. The area goes in the history step alone. */}
              {nearBlock && (
                <Link to="/near-home" state={{ nearBlock }} className="mx-5 inline-flex min-h-[44px] shrink-0 items-center self-start text-sm font-semibold text-teal-300 underline">
                  See what is around you
                </Link>
              )}
              {scopeNote && (
                <p role="status" className="shrink-0 px-5 pb-1 text-[13px] text-stone-300">
                  {scopeNote}{' '}
                  {/* A reader with a town has its pill to go back to (#5637). */}
                  {!townReader && (
                    <Link to="/reels?tab=national" state={null} className="font-semibold text-teal-300 underline">
                      Show all
                    </Link>
                  )}
                </p>
              )}
              <Notice at="line" />
              {prompt && (
                <div className="shrink-0 px-3 pb-2">
                  <SignInToFollow who={` ${prompt.townName}`} login={login} returnTo={window.location.href} follow={{ type: 'place', id: prompt.placeId, name: prompt.townName }} providers={providers} />
                </div>
              )}
              <div className={prompt ? 'min-h-[500px] flex-1' : 'min-h-0 flex-1'}>
                {reel ? (
                  <ReelSlide id={reel.id} index={at} motion={motion} keep={playing} canPrevious={canPrevious} canNext={canNext} onAction={(to) => act(to === 'next' ? 'nextMeeting' : 'previousMeeting')}>
                    <ReelStage reel={reel} playing={playing} following={reader.signedIn && followed.has(reel.jurisdictionId ?? '')} position={position} canPrevious={canPrevious || previousHere !== null} canNext={canNext || nextHere !== null} canPreviousMeeting={canPrevious} canNextMeeting={canNext} before={previousHere ?? clipOfPreviousMeeting} after={nextClip} meetingBefore={clipOfPreviousMeeting} meetingAfter={clipOfNextMeeting} onPlay={() => setPlayingIn(playKey)} onAction={act} onSaved={() => setPrompt(null)} onMap={openMap} wide={wide} onTopic={choice?.kind === 'theme' && choice.value === reel.theme ? undefined : (theme) => choose({ kind: 'theme', value: theme })} onTopicSlug={(slug) => choose({ kind: 'topic', value: slug })} topicSlug={choice?.kind === 'topic' ? choice.value : undefined} onMoment={playMoment} upNext={upNext} onUpNext={playUpNext} holdNext={prompt !== null} backTo={last?.headline ?? null} onBack={goBack} />
                  </ReelSlide>
                ) : ended ? (
                  <ReelsEnd total={totalLeft ?? shown.length} name={label?.name ?? null} onPrevious={() => act('previous')} onClear={clear} />
                ) : (
                  <div className="px-6 py-10 text-center text-stone-200">{empty}</div>
                )}
              </div>
            </>
          )}
        </div>
        {arrows && <ReelPager canPrevious={canPrevious} canNext={reel !== undefined && canNext} onPrevious={() => act('previousMeeting')} onNext={() => act('nextMeeting')} />}
        {beside && (reel ? <MeetingPanel reel={reel} onPlay={playNext} upNext={shown.slice(nextMeetingIndex >= 0 ? nextMeetingIndex : at + 1).slice(0, 3)} onUpNext={playListed} /> : <div className="flex-1" />)}
      </main>
      {mapTab && near && !searching && (
        <Suspense fallback={null}>
          <TopicMap reel={near} tab={mapTab} onTab={openMap} onClose={closeMap} onPlay={playFromMap} onChoose={choose} choice={choice} startAll={mapOnAll} own={townReader ? listedPlaces : undefined} />
        </Suspense>
      )}
      <footer>
        <NeutralLineNote className="bg-stone-950 px-4 py-2 text-center text-[11px] leading-snug text-stone-400 md:mx-auto md:max-w-[465px] md:bg-transparent md:text-stone-600 lg:max-w-none lg:text-stone-400" />
      </footer>
    </div>
  )
}

// CommunityOne Navigator home page. Which Home a reader gets is `homeShape` (#5566, from the prototypes of 2026-12-28):
//   short   no town known: the picture card (the question, the one search box, the weekly email), the Top-10 viral moments,
//           what people are talking about with a picture card a topic, the Reels and Maps tiles, and a link to the whole country's decisions. No feed.
//   feed    a town is known, or the address asks for National, a place or a filter: decisions first, with the next meetings and
//           the weekly email beside them (HomeFeed), then the quotes and the tiles. A signed-in reader with a town has no
//           picture card: their search is in the header.
//   wait    a signed-in reader whose towns are still being read: neither is drawn and then swapped for the other.
// How it works, our mission, Search and the map have pages of their own (`movedHomeSection`). Every figure is a real record or an
// honest empty state (CLAUDE.md, No Fabricated Data).
import { useEffect, useMemo, useState } from 'react'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionSample } from '../api/editions'
import { fetchPlacePhoto } from '../api/placePhoto'
import { fetchPlace } from '../api/places'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import MissionStrip from '../components/MissionStrip'
import Notice from '../components/Notice'
import SiteFooter from '../components/SiteFooter'
import { useHomeOpensOnFeed } from '../hooks/useHomeOpensOnFeed'
import { PLACE_PICKED_EVENT } from '../hooks/usePlacePick'
import { useAuth } from '../contexts/AuthContext'
import { useMyNeighborhood } from '../lib/myNeighborhood'
import { useMyTowns, useOwnTowns, useReaderPlace } from '../hooks/useMyTowns'
import { useTopicStories } from '../hooks/useTopicStories'
import NeutralLineNote from '../components/NeutralLineNote'
import HomeHero, { heroSearchPlace, homeTown, weeklyPlaceId } from '../components/home/HomeHero'
import HomeFeed from '../components/feed/HomeFeed'
import HomeQuotes from '../components/home/HomeQuotes'
import HomeTalking, { talkingTopics } from '../components/home/HomeTalking'
import HomeTiles, { weeklySample } from '../components/home/HomeTiles'
import HomeViral from '../components/home/HomeViral'
import { holdingAt } from '../utils/scrollMemory'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import { SAY_PATH } from '../components/say/sayWords'
import { movedHomeSection } from '../utils/homeSections'
import { ownTown } from '../utils/myTowns'
import { reelsTabLabel } from '../utils/reels'
import { addressPlace, BLOCK_HREF, feedSources, homeShape, homeState, mayBeBlock, NATIONAL_HREF, showsBlock, withoutBlock } from '../utils/feed'
import PanelSkeleton from '../components/loading/PanelSkeleton'

const INK = '#1c1917'

const FONTS = `
.v9 .font-display { font-family: 'Playfair Display', Georgia, serif; }
.v9 .font-body { font-family: 'Source Sans 3', system-ui, sans-serif; }
.v9 .font-mono-x { font-family: 'IBM Plex Mono', monospace; }
.v9 .hide-scroll::-webkit-scrollbar { display: none; }
.v9 .hide-scroll { scrollbar-width: none; }
.v9 { overflow-x: clip; max-width: 100%; }
.v9 .v9-main { box-sizing: border-box; max-width: 100%; }
html { scroll-behavior: smooth; }
/* The feed and one side column; a phone has the feed first. */
.v9 .v9-feed { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; max-width: 1240px; margin: 0 auto; padding: 16px 12px 32px; align-items: start; }
.v9 .v9-center { min-width: 0; }
.v9 .v9-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
@media (min-width: 900px) {
  .v9 .v9-feed { grid-template-columns: minmax(0, 1fr) 300px; padding: 20px 24px 40px; }
}
@media (min-width: 1200px) {
  .v9 .v9-feed { grid-template-columns: minmax(0, 1fr) 340px; }
}
`

/** The weekly email's box beside the feed, and the button that leads to it before a town is known. */
const WEEKLY_ANCHOR = 'town'
const NOWHERE = new URLSearchParams()
const QUIET = 'inline-flex min-h-[44px] items-center text-[15px] font-semibold text-teal-800 underline underline-offset-4'

/**
 * Bring a section of the page into view: the one an address names (`/#quotes`), or the weekly email's box after a town was
 * picked for it. The sections above load their data after this runs and grow, which would leave the section mid-screen
 * (#975), so the scroll settles again a few times while the page fills in, and stops as soon as the reader scrolls, clicks,
 * presses a key or navigates.
 */
function useSettleAt(id: string) {
  useEffect(() => {
    if (!id) return
    // Back, Forward or a reload: the reader is being put where they were in the section, not at its start (#5496).
    if (holdingAt() != null) return
    let userMoved = false
    const stop = () => {
      userMoved = true
    }
    const opts = { passive: true } as const
    window.addEventListener('wheel', stop, opts)
    window.addEventListener('touchstart', stop, opts)
    window.addEventListener('pointerdown', stop, opts)
    window.addEventListener('keydown', stop)
    window.addEventListener('hashchange', stop)
    window.addEventListener('popstate', stop)
    const settle = () => {
      if (userMoved) return
      const el = document.getElementById(id)
      if (!el) return
      const offset = Number.parseFloat(getComputedStyle(el).scrollMarginTop) || 0
      if (Math.abs(el.getBoundingClientRect().top - offset) > 8) el.scrollIntoView({ behavior: 'auto', block: 'start' })
    }
    const raf = requestAnimationFrame(settle)
    // The cards can come in later than the timers on a slow line, and the browser then keeps the wrong part in view (#5566).
    const grows = new ResizeObserver(settle)
    grows.observe(document.body)
    const timers = [300, 800, 1500, 2500, 4000].map((ms) => window.setTimeout(settle, ms))
    timers.push(window.setTimeout(() => grows.disconnect(), 15_000))
    return () => {
      cancelAnimationFrame(raf)
      grows.disconnect()
      timers.forEach((t) => window.clearTimeout(t))
      window.removeEventListener('wheel', stop)
      window.removeEventListener('touchstart', stop)
      window.removeEventListener('pointerdown', stop)
      window.removeEventListener('keydown', stop)
      window.removeEventListener('hashchange', stop)
      window.removeEventListener('popstate', stop)
    }
  }, [id])

}

/** True once a town is picked in the header while Home is open: the reader asked for that town's list. */
function usePickedHere(): boolean {
  const [picked, setPicked] = useState(false)
  useEffect(() => {
    const on = () => setPicked(true)
    window.addEventListener(PLACE_PICKED_EVENT, on)
    return () => window.removeEventListener(PLACE_PICKED_EVENT, on)
  }, [])
  return picked
}

// ── Page ──────────────────────────────────────────────────────────────────
export default function HomeV9() {
  // The town selected, else the account's, else the only one they follow (#5628).
  const { place: location } = useReaderPlace()
  const routerLocation = useLocation()
  // A place carried in the address (?state=&city=) sets the feed's scope (#975; CLAUDE.md: filters carry over via the URL).
  const [address] = useSearchParams()
  const { user } = useAuth()
  // Signed in, Home opens on My block (#6054), unless the address asks for something else or a town was just picked here. A
  // reader with no neighborhood saved, or whose area can't be read, gets their towns. #6021: both requests start at once, beside
  // the reader's towns and topics, under the keys BlockFeed reads.
  const feedFirst = useHomeOpensOnFeed()
  const reader = useReaderFollows()
  // My block is for a signed-in reader alone (#6101). `feedFirst` is true while a sign-in is still being read, so it never
  // flashes away and back.
  const account = feedFirst || reader.signedIn
  const urlParams = useMemo(() => (account ? address : withoutBlock(address)), [account, address])
  const picked = usePickedHere()
  const area = useMyNeighborhood(mayBeBlock(urlParams, picked) ? user?.id : null, 'none')
  const block = showsBlock(urlParams, { signedIn: feedFirst, townPicked: picked, area })
  useMyNeighborhood(block ? user?.id : null, 'decision')
  const params = useMemo(() => (block ? new URLSearchParams(BLOCK_HREF.slice(2)) : urlParams), [block, urlParams])
  useDocumentTitle(null)

  // ── Real data ──
  // The active town and the account's, and the count the menu goes by (#5524): the My town tab lists what Reels plays.
  const own = useOwnTowns()
  const { towns } = useMyTowns()
  const { topics, live, pending: catalogPending, failed: catalogFailed } = useTopicStories()
  const titles = useMemo(() => new Map(live.map((s) => [s.id, s.title])), [live])
  const names = useMemo(() => new Map([...titles, ...towns.flatMap((t) => (t.id ? [[t.id, t.label] as const] : []))]), [titles, towns])
  const sources = useMemo(() => feedSources(reader.follows, topics ?? [], names, own.towns), [reader.follows, topics, names, own.towns])
  // The reader's town needs its id and followed topics need the catalog: hold the feed until both are known, so National never
  // flashes first.
  // My block lists no topic, so it doesn't wait for the catalog.
  const pending = own.pending || reader.pending || (!block && reader.follows.length > 0 && catalogPending && !catalogFailed)
  const shape = homeShape(urlParams, { town: ownTown(location) !== null, sources: sources.length, pending: reader.signedIn && pending })

  // The menu's count of towns, and the words Reels uses. Until we know whether there is a list, the tab opens it all the same.
  const ownTab = { label: reelsTabLabel(towns.length, sources.filter((s) => s.kind === 'topic').length), list: sources.length > 0 || own.pending || reader.pending, town: towns.length > 1 ? 'my towns' : (towns[0]?.name ?? null), block: account }

  // The page's town, and the one the weekly email is for: on National, and on a state's page, still the reader's own.
  const pageTown = homeTown(urlParams, location)
  const town = pageTown ?? homeTown(NOWHERE, location)
  // The town's record, under the same key as its page's, so it is one request. A county's search needs its FIPS.
  const townRecord = useQuery({
    queryKey: town?.id ? ['place', 'by-id', town.id] : ['place', 'by-name', town?.stateCode, town?.name],
    queryFn: () => fetchPlace(town!.id ? { jurisdictionId: town!.id } : { state: town!.stateCode, city: town!.name }),
    enabled: Boolean(town),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  // The town's own photo, under the town page's key. It is the picture at the top, and the weekly email tile's.
  const townId = town ? (town.id ?? townRecord.data?.jurisdiction_id) : undefined
  const townPhoto = useQuery({
    queryKey: ['place-photo', townId],
    queryFn: () => fetchPlacePhoto(townId!),
    enabled: Boolean(townId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const photoWait = Boolean(town) && (townId ? townPhoto.isPending : townRecord.isPending)
  const photo = photoWait ? undefined : (townPhoto.data?.photo ?? null)
  // The feed view's weekly tile asks under the same key, so "See a sample" opens the same edition in both.
  const sample = useQuery({ queryKey: ['editions', 'sample'], queryFn: fetchEditionSample, enabled: shape === 'short', staleTime: 60 * 60_000, retry: 1 })
  // The reader pressed "Get weekly email" and then picked a town: they are taken to that town's box.
  const [wantsWeekly, setWantsWeekly] = useState(false)
  useSettleAt(wantsWeekly && town && shape === 'feed' ? WEEKLY_ANCHOR : routerLocation.hash.replace('#', ''))

  // An old link to a section that is a page of its own now.
  const moved = movedHomeSection(routerLocation.hash, routerLocation.search)
  if (moved) return <Navigate to={moved} replace />
  // The short Home has no quotes: an old link to them opens the page that has them all (#5567).
  if (shape === 'short' && routerLocation.hash === '#quotes') return <Navigate to={SAY_PATH} replace />

  return (
    <div className="v9 font-body" style={{ background: '#fafaf9', minHeight: '100vh', color: INK }}>
      <style>{FONTS}</style>

      {/* ── Shared header ── */}
      <SiteHeader />
      {!feedFirst && <MissionStrip />}
      <AuthErrorBanner />

      <main id="main-content" tabIndex={-1} style={{ outline: 'none' }}>
      {feedFirst ? (
        <h1 className="sr-only">What your local government is deciding</h1>
      ) : (
        <>
          {/* The picture card: the question, and the one search box (the header has none on this page). */}
          <HomeHero
            overFeed={shape !== 'short'}
            place={heroSearchPlace(urlParams, location, pageTown, townRecord.data)}
            photo={pageTown ? photo : null}
            sample={weeklySample(sample.data)?.to ?? null}
            onWeekly={() => setWantsWeekly(true)}
          />
        </>
      )}
      {shape === 'short' ? (
        <>
          <div className="mx-auto max-w-[1240px] space-y-6 px-4 pt-4 min-[900px]:space-y-8 min-[900px]:px-6 min-[900px]:pt-5">
            <HomeViral />
            <HomeTalking topics={talkingTopics(live)} waiting={catalogPending} />
          </div>
          <HomeTiles town={null} placeId={undefined} photo={null} short />
          {/* This reader's one way to the whole country: they have no town, and the header offers them no National. */}
          <nav aria-label="More to explore" className="flex justify-center px-4 pt-2" data-testid="home-quiet-links">
            <Link to={NATIONAL_HREF} className={QUIET} data-testid="home-national-link">Decisions across the U.S.</Link>
          </nav>
        </>
      ) : (
        <>
          {shape === 'wait' || (pending && !addressPlace(urlParams)) ? (
            <div className="v9-feed"><PanelSkeleton what="your feed" minHeight={420} /></div>
          ) : (
            <HomeFeed
              params={params}
              sources={sources}
              own={ownTab}
              ownFailed={own.failed}
              saved={location}
              town={town}
              townId={town ? weeklyPlaceId(town, townRecord.data) : undefined}
              townPending={Boolean(town) && townRecord.isPending}
              towns={towns}
              reader={reader}
              live={live}
              titles={titles}
              askBlock={feedFirst && area.data?.following === false}
              weeklyAsked={wantsWeekly}
              onWeekly={() => setWantsWeekly(true)}
            />
          )}
          {/* What people say at meetings (#5492): one card a topic, with one speaker for and one against. */}
          <HomeQuotes state={homeState(urlParams, town?.stateCode)} />
          <HomeTiles town={town} placeId={town ? weeklyPlaceId(town, townRecord.data) : undefined} photo={photo} />
        </>
      )}
      {/* Small print only (owner, 2026-12-25). Home must still carry the line (#4881). */}
      <NeutralLineNote className="mx-auto mb-6 mt-4 max-w-[60em] px-4 text-center text-xs text-[#57534e]" />
      </main>
      <SiteFooter />
      {/* Home is drawn outside Layout, which has the site's other one (#5593). */}
      <Notice />
    </div>
  )
}

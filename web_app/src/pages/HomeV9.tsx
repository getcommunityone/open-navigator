// CommunityOne Navigator home page: the feed.
//   top     a picture card (#5484, #5532): "What is your local government deciding?", the one search box and the town's weekly
//           email; then what people say at meetings, and three tiles (Reels, Maps, Weekly email);
//   feed    meeting cards on two tabs: My town (the reader's towns and what they follow) and National;
//   rail    my towns, topics, where your taxes go and government spending (under the feed on a phone);
//   below   #how-it-works (Our Impact, Our Mission) and #search.
//   A signed-in reader with a town opens straight on the feed: the search is in the header, the weekly email in the rail, and
//   the quotes and tiles come after the feed.
// The map and Data Stories are on /maps. Every figure is a real record or an honest empty state (CLAUDE.md, No Fabricated Data).
import { useEffect, useMemo } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlacePhoto } from '../api/placePhoto'
import { fetchPlace } from '../api/places'
import { townSearchPlace } from '../utils/searchSection'
import MoneyMovesTeaser from '../components/MoneyMovesTeaser'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import MissionStrip from '../components/MissionStrip'
import SiteFooter from '../components/SiteFooter'
import { useHomeOpensOnFeed } from '../hooks/useHomeOpensOnFeed'
import { useMeetingHighlights } from '../hooks/useMeetingHighlights'
import { useMyTowns, useOwnTowns } from '../hooks/useMyTowns'
import { useTopicStories } from '../hooks/useTopicStories'
import HomeAbout from '../components/home/HomeAbout'
import NeutralLineNote from '../components/NeutralLineNote'
import SearchSection from '../components/search/SearchSection'
import HomeHero, { heroSearchPlace, homeTown, weeklyPlaceId } from '../components/home/HomeHero'
import Feed from '../components/feed/Feed'
import TaxBillCard from '../components/feed/TaxBillCard'
import { FollowedTopics, MyTownsCard, RailLinks, SuggestedTopics, WeeklyEmailCard } from '../components/feed/FeedRails'
import HomeQuotes from '../components/home/HomeQuotes'
import HomeTiles from '../components/home/HomeTiles'
import { holdingAt } from '../utils/scrollMemory'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import { movedHomeSection } from '../utils/homeSections'
import { ownTown } from '../utils/myTowns'
import { reelsTabLabel } from '../utils/reels'
import { addressPlace, feedScope, feedSources, nationalInstead } from '../utils/feed'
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

// ── Page ──────────────────────────────────────────────────────────────────
export default function HomeV9() {
  const { location } = useLocationContext()
  const routerLocation = useLocation()
  // A place carried in the address (?state=&city=) sets the feed's scope (#975; CLAUDE.md: filters carry over via the URL).
  const [urlParams] = useSearchParams()
  useDocumentTitle(null)

  // When arriving from another page via a hash such as `/#how-it-works`, scroll to the section once it has rendered.
  // The sections above load their data after this runs and grow, which would leave the section mid-screen (#975), so
  // the scroll settles again a few times while the page fills in, and stops as soon as the reader scrolls, clicks,
  // presses a key or navigates.
  useEffect(() => {
    const id = window.location.hash.replace('#', '')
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
    const timers = [300, 800, 1500, 2500, 4000].map((ms) => window.setTimeout(settle, ms))
    return () => {
      cancelAnimationFrame(raf)
      timers.forEach((t) => window.clearTimeout(t))
      window.removeEventListener('wheel', stop)
      window.removeEventListener('touchstart', stop)
      window.removeEventListener('pointerdown', stop)
      window.removeEventListener('keydown', stop)
      window.removeEventListener('hashchange', stop)
      window.removeEventListener('popstate', stop)
    }
  }, [])

  // ── Real data ──
  const reader = useReaderFollows()
  const feedFirst = useHomeOpensOnFeed()
  // The active town and the account's, and the count the menu goes by (#5524): the My town tab lists what Reels plays.
  const own = useOwnTowns()
  const { towns } = useMyTowns()
  const { topics, live, pending: catalogPending, failed: catalogFailed } = useTopicStories()
  const titles = useMemo(() => new Map(live.map((s) => [s.id, s.title])), [live])
  const names = useMemo(() => new Map([...titles, ...towns.flatMap((t) => (t.id ? [[t.id, t.label] as const] : []))]), [titles, towns])
  const sources = useMemo(() => feedSources(reader.follows, topics ?? [], names, own.towns), [reader.follows, topics, names, own.towns])
  const scope = feedScope(urlParams, sources)
  // The reader's town needs its id and followed topics need the catalog: hold the feed until both are known, so National never
  // flashes first.
  const waiting = !addressPlace(urlParams) && (own.pending || reader.pending || (reader.follows.length > 0 && catalogPending && !catalogFailed))

  // The menu's count of towns, and the words Reels uses. Until we know whether there is a list, the tab opens it all the same.
  const ownTab = { label: reelsTabLabel(towns.length, sources.filter((s) => s.kind === 'topic').length), list: sources.length > 0 || own.pending || reader.pending }

  const town = homeTown(urlParams, location)
  // Government spending and the lenses follow the feed's place, else the reader's town.
  const place = scope.mode === 'all' ? scope.place : town ? { stateCode: town.stateCode, city: town.name } : null
  const feedPlace = scope.mode === 'all' ? scope.place : null
  const highlights = useMeetingHighlights({ national: !feedPlace, stateCode: feedPlace?.stateCode, city: feedPlace?.city ?? undefined })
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
  // An old link to the map or Data Stories, which are on /maps now.
  const moved = movedHomeSection(routerLocation.hash, routerLocation.search)
  if (moved) return <Navigate to={moved} replace />

  const quotesAndTiles = (
    <>
      {/* What people say at meetings (#5492): one card a topic, with one speaker for and one against. */}
      <HomeQuotes />
      <HomeTiles town={town} placeId={town ? weeklyPlaceId(town, townRecord.data) : undefined} photo={photo} />
    </>
  )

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
          {/* The picture card: the question, the one search box (the header has none on this page) and the town's weekly email. */}
          <HomeHero
            town={town}
            record={townRecord.data}
            recordPending={Boolean(town) && townRecord.isPending}
            place={heroSearchPlace(urlParams, location, town, townRecord.data)}
            photo={photo}
          />
          {quotesAndTiles}
        </>
      )}
      <div className="v9-feed">
        <div className="v9-center">
          {waiting ? <PanelSkeleton what="your feed" minHeight={420} /> : <Feed scope={scope} params={urlParams} highlights={highlights} own={ownTab} notice={nationalInstead(urlParams, scope, ownTown(location), own.failed)} />}
        </div>
        <aside className="v9-rail" aria-label="My towns, topics and taxes">
          <MyTownsCard towns={towns} reader={reader} />
          {feedFirst && town && <WeeklyEmailCard town={town} placeId={weeklyPlaceId(town, townRecord.data)} />}
          <FollowedTopics reader={reader} titles={titles} />
          <SuggestedTopics live={live} reader={reader} />
          <TaxBillCard />
          <MoneyMovesTeaser
            national={!place}
            stateCode={place?.stateCode}
            city={place?.city ?? undefined}
            county={place && location?.state === place.stateCode ? location?.county || undefined : undefined}
            window={highlights.when.window}
            placeLabel={place ? place.city || place.stateCode : 'the U.S.'}
          />
          {feedFirst && <RailLinks />}
        </aside>
      </div>
      {feedFirst && <div className="pb-8">{quotesAndTiles}</div>}

      {/* Small print only (owner, 2026-12-25). Home must still carry the line (#4881). */}
      <HomeAbout neutralLine={<NeutralLineNote className="mx-auto mt-5 max-w-[60em] text-center text-xs text-[#57534e]" />} />

      {/* Search on home itself (#5277): held to the reader's town when there is one. */}
      <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '0 24px 40px' }}>
        <SearchSection
          boxOnly
          place={town ? townSearchPlace(town, townRecord.data) : undefined}
        />
      </div>
      </main>
      <SiteFooter />
    </div>
  )
}

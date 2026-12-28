// CommunityOne Navigator home page: the feed.
//   left    the reader's place and the topics they follow;
//   middle  "What is your local government deciding?" and search, then meeting cards: followed topics and places,
//           else the country (or the place the address names);
//   On a phone the reader's place comes first (#5474), then the headline and search, the followed topics and the feed.
//   right   topics to follow, where your taxes go, government spending and Maps (below the feed on a phone);
//   below   #how-it-works (Our Impact, Our Mission) and #search.
// The map and Data Stories are on /maps. Every figure is a real record or an honest empty state (CLAUDE.md, No Fabricated Data).
import { useEffect, useMemo } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../api/places'
import { townSearchPlace } from '../utils/searchSection'
import MoneyMovesTeaser from '../components/MoneyMovesTeaser'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { useMediaQuery } from '../hooks/useMediaQuery'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import SiteFooter from '../components/SiteFooter'
import { useMeetingHighlights } from '../hooks/useMeetingHighlights'
import { useTopicStories } from '../hooks/useTopicStories'
import HomeAbout from '../components/home/HomeAbout'
import NeutralLineNote from '../components/NeutralLineNote'
import SearchSection from '../components/search/SearchSection'
import HomeHero, { homeTown } from '../components/home/HomeHero'
import Feed from '../components/feed/Feed'
import TaxBillCard from '../components/feed/TaxBillCard'
import { FollowedTopics, MapsCard, SuggestedTopics, YourPlace } from '../components/feed/FeedRails'
import ReelsStrip from '../components/reels/ReelsStrip'
import { useReaderFollows } from '../components/feed/useReaderFollows'
import { movedHomeSection } from '../utils/homeSections'
import { addressPlace, feedScope, feedSources } from '../utils/feed'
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
/* A phone stacks: the reader's place, headline and search, followed topics, feed, then suggestions. */
.v9 .v9-feed { display: grid; grid-template-columns: minmax(0, 1fr); grid-template-areas: 'head' 'left' 'feed' 'right'; gap: 20px; max-width: 1240px; margin: 0 auto; padding: 20px 16px 40px; align-items: start; }
.v9 .v9-head { grid-area: head; min-width: 0; }
.v9 .v9-left { grid-area: left; display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.v9 .v9-center { grid-area: feed; min-width: 0; }
.v9 .v9-right { grid-area: right; display: flex; flex-direction: column; gap: 16px; min-width: 0; }
@media (min-width: 900px) {
  .v9 .v9-feed { grid-template-columns: 260px minmax(0, 1fr); grid-template-areas: 'left head' 'left feed' 'right feed'; grid-template-rows: auto auto 1fr; padding-left: 24px; padding-right: 24px; }
}
@media (min-width: 1200px) {
  .v9 .v9-feed { grid-template-columns: 270px minmax(0, 1fr) 290px; grid-template-areas: 'left head right' 'left feed right'; grid-template-rows: auto 1fr; }
}
`

// ── Page ──────────────────────────────────────────────────────────────────
export default function HomeV9() {
  const { location } = useLocationContext()
  const routerLocation = useLocation()
  // A place carried in the address (?state=&city=) sets the feed's scope (#975; CLAUDE.md: filters carry over via the URL).
  const [urlParams] = useSearchParams()
  useDocumentTitle(null)
  // One column below 900px: the same query as the styles at the top of this file, so the two can't disagree at a
  // part-pixel width. There the reader's place is drawn first (#5474).
  const phone = !useMediaQuery('(min-width: 900px)')

  // When arriving from another page via a hash such as `/#how-it-works`, scroll to the section once it has rendered.
  // The sections above load their data after this runs and grow, which would leave the section mid-screen (#975), so
  // the scroll settles again a few times while the page fills in, and stops as soon as the reader scrolls, clicks,
  // presses a key or navigates.
  useEffect(() => {
    const id = window.location.hash.replace('#', '')
    if (!id) return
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
  const { topics, live, pending: catalogPending, failed: catalogFailed } = useTopicStories()
  const titles = useMemo(() => new Map(live.map((s) => [s.id, s.title])), [live])
  const sources = useMemo(() => feedSources(reader.follows, topics ?? [], titles), [reader.follows, topics, titles])
  const scope = feedScope(urlParams, sources)
  // Followed topics need the catalog; hold the feed until it is known, so National never flashes first.
  const waiting = !addressPlace(urlParams) && (reader.pending || (reader.follows.length > 0 && catalogPending && !catalogFailed))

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
  const placeQuery = feedPlace
    ? `?${new URLSearchParams({ state: feedPlace.stateCode, ...(feedPlace.city ? { city: feedPlace.city } : {}) })}`
    : ''

  // An old link to the map or Data Stories, which are on /maps now.
  const moved = movedHomeSection(routerLocation.hash, routerLocation.search)
  if (moved) return <Navigate to={moved} replace />

  return (
    <div className="v9 font-body" style={{ background: '#fafaf9', minHeight: '100vh', color: INK }}>
      <style>{FONTS}</style>

      {/* ── Shared header ── */}
      <SiteHeader />
      <AuthErrorBanner />

      <main id="main-content" tabIndex={-1} style={{ outline: 'none' }}>
      <div className="v9-feed">
        <div className="v9-head">
          {/* Drawn once: here on a phone, at the head of the left column on a computer. */}
          {phone && (
            <div className="mb-5">
              <YourPlace town={town} reader={reader} />
            </div>
          )}
          <div className="rounded-2xl border border-stone-200 bg-white p-4 sm:p-5">
            <HomeHero compact town={null} query={placeQuery} topics={live.map((t) => ({ slug: t.id, title: t.title }))} />
          </div>
        </div>
        <aside className="v9-left" aria-label={phone ? 'Topics you follow' : 'Your place and follows'}>
          {!phone && <YourPlace town={town} reader={reader} />}
          <FollowedTopics reader={reader} titles={titles} />
        </aside>
        <div className="v9-center">
          {waiting ? <PanelSkeleton what="your feed" minHeight={420} /> : <Feed scope={scope} params={urlParams} highlights={highlights} />}
        </div>
        <aside className="v9-right" aria-label="Suggestions">
          <ReelsStrip />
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
          <MapsCard />
        </aside>
      </div>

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

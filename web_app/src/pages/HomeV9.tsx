// CommunityOne Navigator home page: one page the header menu scrolls (#5385, owner 2026-12-25).
//   the top        "What is your local government deciding?" and search; a reader with a town sees its stories instead;
//   #town          the reader's town (or the box to find it), its meetings, taxes and government spending;
//   #national      the Data Stories tiles;
//   #how-it-works  Our Impact and Our Mission;
//   #search        the search box.
// Every figure is a real record or an honest empty state (CLAUDE.md, No Fabricated Data).
import { useEffect, useState } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../api/places'
import { townSearchPlace } from '../utils/searchSection'
import MoneyGameModal from '../components/MoneyGameModal'
import MoneyMovesTeaser from '../components/MoneyMovesTeaser'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import SiteFooter from '../components/SiteFooter'
import { MeetingHighlightsTabs } from '../components/place/MeetingHighlights'
import { useMeetingHighlights } from '../hooks/useMeetingHighlights'
import { useTopicStories } from '../hooks/useTopicStories'
import FindMyTown from '../components/home/FindMyTown'
import HomeAbout from '../components/home/HomeAbout'
import NeutralLineNote from '../components/NeutralLineNote'
import NationalDataStories from '../components/home/NationalDataStories'
import SearchSection from '../components/search/SearchSection'
import HomeDoor from '../components/home/HomeDoor'
import HomeHero, { homeTown } from '../components/home/HomeHero'
import { movedHomeSection } from '../utils/homeSections'
import { STATE_CODES } from '../lib/usStates'
import { stateName } from '../utils/routeMeta'
import { homeDrilledPlace } from '../utils/headerPlace'

// The brand teal, the same as the data stories' primary action and Tailwind's primary-600 (#975).
const TEAL = '#0f766e'
const INK = '#1c1917'

const FONTS = `
.v9 .font-display { font-family: 'Playfair Display', Georgia, serif; }
.v9 .font-body { font-family: 'Source Sans 3', system-ui, sans-serif; }
.v9 .font-mono-x { font-family: 'IBM Plex Mono', monospace; }
.v9 .hide-scroll::-webkit-scrollbar { display: none; }
.v9 .hide-scroll { scrollbar-width: none; }
.v9 { overflow-x: clip; max-width: 100%; }
.v9 .v9-main { box-sizing: border-box; max-width: 100%; }
.v9 .v9-money-hook-text { flex: 1; min-width: 0; }
html { scroll-behavior: smooth; }
@media (max-width: 760px) {
  .v9 .v9-main { padding-left: 16px !important; padding-right: 16px !important; }
  .v9 .v9-money-hook-text { min-width: 0 !important; }
  .v9 .v9-money-hook { padding: 14px 16px !important; gap: 12px !important; flex-direction: column !important; align-items: stretch !important; }
  .v9 .v9-money-hook-cta { width: 100%; text-align: center; }
}
`

/** Where your taxes go: opens the real calculator, which asks for a place when none is known. No figure is shown here. */
function MoneyHookBanner() {
  const { location } = useLocationContext()
  const [modal, setModal] = useState<null | 'estimate' | 'grandkids'>(null)

  return (
    <section style={{ paddingTop: 22 }}>
      {/* Compact teal banner — the screenshot's "money on the line" hook. */}
      <div
        className="v9-money-hook"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 16,
          flexWrap: 'wrap',
          background: '#ecfdf5',
          border: '1px solid #99f6e4',
          borderRadius: 16,
          padding: '16px 22px',
        }}
      >
        <span style={{ fontSize: 30, lineHeight: 1, flexShrink: 0 }}>💵</span>
        <div className="v9-money-hook-text" style={{ flex: 1, minWidth: 0 }}>
          <div className="font-display" style={{ fontSize: 'clamp(19px, 2.4vw, 23px)', fontWeight: 800, lineHeight: 1.15, color: INK }}>
            Where your taxes go
          </div>
          <div style={{ fontSize: 14, color: '#57534e', marginTop: 4 }}>
            See what you pay in local taxes and what it pays for. About 90 seconds.{' '}
            <button type="button" onClick={() => setModal('grandkids')} style={{ background: 'none', border: 0, padding: '4px 0', font: 'inherit', fontWeight: 600, color: '#115e59', textDecoration: 'underline', cursor: 'pointer' }}>
              Or see how children here do as adults
            </button>
          </div>
        </div>
        <button
          type="button"
          className="v9-money-hook-cta"
          onClick={() => setModal('estimate')}
          style={{ background: TEAL, color: '#fff', border: 'none', borderRadius: 999, padding: '12px 24px', fontSize: 15, fontWeight: 700, cursor: 'pointer', fontFamily: 'inherit', whiteSpace: 'nowrap', flexShrink: 0 }}
        >
          See my tax bill
        </button>
      </div>

      <MoneyGameModal
        open={modal !== null}
        onClose={() => setModal(null)}
        stateCode={location?.state}
        city={location?.city || undefined}
        county={location?.county || undefined}
        requestedLabel={location?.city || location?.county || location?.state || undefined}
        initialStage={modal === 'grandkids' ? 'grandkids' : 'estimate'}
      />
    </section>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────
export default function HomeV9() {
  const { location } = useLocationContext()
  const routerLocation = useLocation()
  // A place carried in the address (?state=&city=, e.g. from a header tab on a scoped page) sets the whole page's
  // scope, ahead of the saved location, without overwriting it (#975; CLAUDE.md: filters carry over via the URL).
  const [urlParams] = useSearchParams()
  // National in the address (#1285, `?scope=national`), so a refresh, a deep link and the header agree.
  const urlNational = urlParams.get('scope') === 'national'
  const urlState = (urlParams.get('state') ?? '').trim().toUpperCase()
  const urlHasPlace = STATE_CODES.includes(urlState)
  // #2719: a state a topic map is drilled into (`map_state`) is the page's place while it lasts; the place before it (the
  // address's, else the saved one, else National) comes back when the drill ends. Another state drops the city.
  const drilledPlace = homeDrilledPlace(urlParams, location)
  const locState = drilledPlace ? drilledPlace.stateCode : urlHasPlace ? urlState : location?.state || undefined
  const locCity = drilledPlace ? drilledPlace.city || undefined : urlHasPlace ? (urlParams.get('city') ?? '').trim() || undefined : location?.city || undefined

  // ── Location level: City / State / National, the most specific the place supports ──
  type Level = 'city' | 'state' | 'national'
  useDocumentTitle(null)

  // The active scope flows into every place-scoped query below.
  const effLevel: Level = drilledPlace ? (locCity ? 'city' : 'state') : urlNational ? 'national' : locCity ? 'city' : locState ? 'state' : 'national'
  const national = effLevel === 'national' || !locState
  const stateCode = national ? undefined : locState
  const city = effLevel === 'city' ? locCity : undefined
  const placeLabel =
    effLevel === 'national' || !locState
      ? 'the U.S.'
      : effLevel === 'state'
        ? locState
        : locCity || location?.county || locState

  // When arriving from another page via a hash such as `/#data-stories` (a story's Close),
  // scroll to the requested in-page section once it has rendered.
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
  // What's New, Contested and Raised Eyebrows, shared with the Your town pages (#4204).
  const highlights = useMeetingHighlights({ national, stateCode, city })
  const { when } = highlights
  const local = !national && Boolean(stateCode)

  // The place home shows goes through each door with the reader.
  const doorParams = new URLSearchParams()
  if (!national && stateCode) {
    doorParams.set('state', stateCode)
    if (city) doorParams.set('city', city)
  }
  const doorQuery = doorParams.toString() ? `?${doorParams}` : ''
  const town = homeTown(urlParams, location)
  const { live: homeTopics } = useTopicStories()
  // The town's record, under the same key as HomeYourTown's, so it is one request. A county's search needs its FIPS.
  const townRecord = useQuery({
    queryKey: town?.id ? ['place', 'by-id', town.id] : ['place', 'by-name', town?.stateCode, town?.name],
    queryFn: () => fetchPlace(town!.id ? { jurisdictionId: town!.id } : { state: town!.stateCode, city: town!.name }),
    enabled: Boolean(town),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const hero = <HomeHero town={town} query={doorQuery} topics={homeTopics.map((t) => ({ slug: t.id, title: t.title }))} />

  /** The place's meetings, where its taxes go and government spending: under the town, or under National with no town. */
  const placeAndMoney = (
    <>
      <section id="places" style={{ scrollMarginTop: 'calc(var(--site-header-h, 104px) + 8px)' }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 12, margin: '30px 0 0' }}>
        <h2 className="font-display" style={{ fontSize: 26, fontWeight: 700, margin: 0, color: '#1c1917' }} data-testid="places-heading">
          {national || !stateCode ? 'Meetings across the country' : city ? `${city}, ${stateCode}` : (stateName(stateCode) ?? stateCode)}
        </h2>
        <HomeDoor to={`/your-town${doorQuery}`} label={!national && stateCode && city ? `Open ${city}'s page` : 'Open your town'} />
      </div>
      <MeetingHighlightsTabs data={highlights} placeLabel={placeLabel} national={national} />
      </section>

      <MoneyHookBanner />

      <section style={{ marginTop: 16, paddingBottom: 44 }}>
        <MoneyMovesTeaser
          national={national}
          stateCode={stateCode}
          city={city}
          county={stateCode && location?.state === stateCode ? location?.county || undefined : undefined}
          window={when.window}
          placeLabel={placeLabel}
        />
      </section>
    </>
  )

  // An old link to a section that now has its own page (#4138).
  const moved = movedHomeSection(routerLocation.hash, routerLocation.search)
  if (moved) return <Navigate to={moved} replace />

  return (
    <div className="v9 font-body" style={{ background: '#fafaf9', minHeight: '100vh', color: INK }}>
      <style>{FONTS}</style>

      {/* ── Shared header ── */}
      <SiteHeader />
      <AuthErrorBanner />

      <main id="main-content" tabIndex={-1} style={{ outline: 'none' }}>
      {town ? (
        <div id="town" style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}>
          {hero}
          {local && <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '0 24px' }}>{placeAndMoney}</div>}
        </div>
      ) : (
        <>
          {hero}
          {/* With no town, Your Town asks for it first; its weekly email is offered there, never at the top (#5385).
              `data-asks`: the header doesn't mark Your Town as the section being read before the reader reaches it. */}
          <div id="town" data-asks style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}>
            <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '0 24px' }}>
              <section aria-labelledby="home-find-town-h" data-testid="home-find-town" style={{ padding: '24px 0 28px', maxWidth: 640 }}>
                <h2 id="home-find-town-h" className="font-display text-2xl font-bold text-gray-900">Your town</h2>
                <p className="mb-3 mt-1 text-gray-700">Find your town to see its meetings and subscribe to its weekly email.</p>
                <FindMyTown />
              </section>
              {local && placeAndMoney}
            </div>
          </div>
        </>
      )}

      {/* With no town the hero sits above #national, so the National menu item lands on Data Stories. */}
      <div id="national" style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}>
        <NationalDataStories />
        {!local && <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '0 24px' }}>{placeAndMoney}</div>}
      </div>

      {/* Small print only (owner, 2026-12-25). Home must still carry the line (#4881). */}
      <HomeAbout neutralLine={<NeutralLineNote className="mx-auto mt-5 max-w-[60em] text-center text-xs text-[#57534e]" />} />

      {/* Search on home itself (#5277): held to the reader's town when home leads with it. */}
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

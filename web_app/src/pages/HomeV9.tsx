// CommunityOne Navigator home page (#4138), in this order:
//   1. what the site is for, one box to find your town (a returning reader sees their town), and the three main sections;
//   2. the data story map and its numbers card;
//   3. the place's meetings, one list at a time;
//   4. where your taxes go, and government spending;
//   5. how we know: sources, methods, corrections, who we are.
// Search, How it works and Impact have their own pages; their old home anchors lead there (movedHomeSection). Every figure
// is a real record or an honest empty state (CLAUDE.md, No Fabricated Data).
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom'
import MoneyGameModal from '../components/MoneyGameModal'
import MoneyMovesTeaser from '../components/MoneyMovesTeaser'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { PLACE_PICKED_EVENT, usePlacePick } from '../hooks/usePlacePick'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import SiteHeader from '../components/SiteHeader'
import AuthErrorBanner from '../components/AuthErrorBanner'
import SiteFooter from '../components/SiteFooter'
import { MeetingHighlightsTabs } from '../components/place/MeetingHighlights'
import { useMeetingHighlights } from '../hooks/useMeetingHighlights'
import { useTopicStories } from '../hooks/useTopicStories'
import HomeDataStories from '../components/home/HomeDataStories'
import HomeDoor from '../components/home/HomeDoor'
import HomeHero, { homeTown } from '../components/home/HomeHero'
import { movedHomeSection } from '../utils/homeSections'
import { STATE_CODES } from '../lib/usStates'
import { stateName } from '../utils/routeMeta'
import { MAP_STATE_PARAM } from '../utils/mapDrill'
import { homeDrilledPlace } from '../utils/headerPlace'
import { NEUTRAL_LINE } from '../utils/neutralLine'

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
.v9 .v9-trust-link { display: inline-flex; align-items: center; min-height: 44px; color: #115e59; font-size: 16px; font-weight: 600; text-decoration: underline; text-underline-offset: 4px; }
.v9 .v9-trust-link:focus-visible { outline: 2px solid #0f766e; outline-offset: 2px; }
.v9 .home-stories { background: #fff; border-bottom: 1px solid #e7e5e4; padding: 28px 24px 30px; }
.v9 .home-stories-inner { max-width: 1180px; margin: 0 auto; }
/* #2626: on a wide screen the hero fills the first screen, so the next section's heading never shows cut at the bottom edge. */
@media (min-width: 768px) { .v9 .home-stories { box-sizing: border-box; min-height: calc(100svh - var(--site-header-h, 104px)); } }
.v9 .home-story-card { display: grid; grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.2fr); gap: 28px; align-items: start; }
/* Tall state maps (e.g. Alabama, #1498): give the map more width, stretch the text column so Start sits at the map foot. */
.v9 .home-story-card[data-scope-level="state"] { grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.35fr); align-items: stretch; gap: 20px 32px; }
.v9 .home-story-card[data-scope-level="state"] .home-story-map .stance-map-svg { max-height: min(68vh, 640px); }
/* #2503: the map card holds all its rows (the last one is no longer cut mid-row) by tightening their padding. */
.v9 .home-story-map [data-callout] .home-kpi-row { padding: 2px 0; }
.v9 .home-story-stepup { margin: 0 0 6px; display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 10px; font-size: 13px; line-height: 1.35; font-weight: 600; color: #9a3412; }
/* #2669: 14px where the column has room; a phone keeps 13px so the line stays one line. */
@media (min-width: 768px) { .v9 .home-story-stepup { font-size: 14px; } }
.v9 .home-story-stepup-btn { font-size: 13px; font-weight: 600; color: #0f766e; text-decoration: underline; background: none; border: 0; padding: 4px 0; cursor: pointer; min-height: 28px; }
.v9 .home-story-eyebrow { margin: 0; font-size: 11.5px; letter-spacing: 0.01em; color: #0f766e; font-weight: 600; }
/* Sized so a three-line title, the subhead and both buttons fit one laptop screen (#1176). */
.v9 .home-story-headline { font-size: clamp(24px, 2.5vw, 36px); font-weight: 800; line-height: 1.12; letter-spacing: -0.015em; margin: 6px 0 10px; color: #1c1917; }
.v9 .home-story-text { min-width: 0; overflow-x: clip; }
.v9 .home-story-subhead { margin: 0; font-size: clamp(15px, 1.3vw, 17px); line-height: 1.5; color: #44403c; max-width: 100%; overflow-wrap: anywhere; }
.v9 .home-story-basis { margin: 8px 0 0; font-size: 14px; color: #57534e; }
.v9 .story-basis-more { margin-top: 6px; font-size: 14px; color: #57534e; }
.v9 .story-basis-more > summary { cursor: pointer; color: #0f766e; font-weight: 600; }
/* Always reachable (owner, 2026-11-26): when the card pushes the buttons below the fold, they stick to the bottom of
   the screen until their own place scrolls into view, then sit there. */
.v9 .home-story-actions { position: sticky; bottom: 0; z-index: 5; width: 100%; box-sizing: border-box; align-self: stretch;
  padding: 12px 0 calc(12px + env(safe-area-inset-bottom, 0px));
  background: #fff; border-top: 1px solid #e7e5e4; }
.v9 .home-story-drill { margin: 10px 0 0; font-size: 13.5px; color: #57534e; }
.v9 .home-story-drill strong { color: #1c1917; }
.v9 .home-story-map { position: relative; }
/* #2639: readable sizes for the words around the map and in its card (were 11-12px). The map's controls grow on a wide
   screen only, where the row has room; the card's rows and "What happens next" grow everywhere. */
/* #2669: the phone too: the controls at 14px; the Compare row's checkbox reads "Leave no-side places grey" and fits the row. */
.v9 .home-story-map .topic-question-menu, .v9 .home-story-map .topic-compare-menu { font-size: 14px; }
.v9 .home-story-map .topic-question-menu .folio-select, .v9 .home-story-map .topic-compare-menu .folio-select { font-size: 14px; }
@media (min-width: 768px) {
  .v9 .home-story-map .topic-question-menu, .v9 .home-story-map .topic-compare-menu { font-size: 14px; }
  .v9 .home-story-map .topic-question-menu .folio-select, .v9 .home-story-map .topic-compare-menu .folio-select { font-size: 14px; }
}
.v9 .home-story-map details > summary { font-size: 14px; color: #44403c; }
/* Round 39: a closed disclosure was still laid out. An author display rule beats the browser's
   hide, so on the phone the "How to read this map" notes painted through the first screen.
   Closed means closed. */
.v9 .home-stories details:not([open]) > :not(summary) { display: none; }
.v9 .home-kpi-eyebrow { font-size: 14px; }
/* #2646: the map's count line wraps in balanced lines, never one word ("nationwide") alone on the second. */
.v9 .home-story-map .chart-frame-title { text-wrap: balance; }
.v9 .home-story-start { text-wrap: balance; }
.v9 .home-outcomes-h { font-size: 14px; }
/* #2679: the tiles' eyebrow and line at 14px, like the rest of the hero column. */
.v9 .home-outcome-eyebrow { font-size: 14px; }
.v9 .home-outcome-line { font-size: 14px; }
/* #2702, #2697: the card's "What happens next · Alabama" label at 14px in near-black, wrapping in balanced lines. */
.v9 .home-kpi-whose { font-size: 14px; color: #1c1917; text-wrap: balance; }
/* #2712: the national page's rows hold four-digit counts ("2,232"), so the number column is wide enough for them. */
.v9 .home-kpi-num { flex-basis: 3.8rem; }
/* #2635: the map's colour key at a readable size (ChartFrame draws it at 11px). */
.v9 .home-story-map .chart-frame-legend { font-size: 14px; line-height: 1.35; }
/* The state's county map (#1307) fits the first screen like the national map: capped by height, centred. */
.v9 .home-story-map .stance-map-svg { max-height: min(56vh, 520px); width: auto; max-width: 100%; margin: 0 auto; }
/* The map never pushes the card past one screen (#1176): capped by height, kept centred at its aspect ratio. */
.v9 .home-story-map > svg, .v9 .home-story-map svg[role="img"] { max-height: min(60vh, 560px); width: auto; max-width: 100%; margin: 0 auto; }
.v9 .home-topic-companies { border-top: 1px solid #e7e5e4; padding: 14px 18px 16px; }
.v9 .home-topic-companies h3 { margin: 0 0 10px; font-size: 12px; letter-spacing: 0.01em; color: #44403c; font-weight: 600; }
.v9 .home-topic-companies-note { margin: 8px 0 0; font-size: 13.5px; color: #57534e; }
.v9 .home-topic-companies-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.v9 .home-topic-company { border: 1px solid #e7e5e4; border-radius: 12px; padding: 12px 14px; min-width: 0; }
.v9 .home-topic-company-name { margin: 0; font-weight: 700; font-size: 15px; color: #1c1917; }
.v9 .home-topic-company-name a { color: inherit; }
.v9 .home-topic-company-brands { font-weight: 400; font-size: 13px; color: #78716c; }
.v9 .home-topic-company-counts { margin: 4px 0 0; font-size: 13.5px; color: #44403c; }
.v9 .home-topic-company-counts a { color: #0f766e; font-weight: 700; }
.v9 .home-topic-company-quote { margin: 8px 0 0; padding-left: 10px; border-left: 2px solid #0f766e; font-size: 13.5px; font-style: italic; line-height: 1.45; color: #44403c; overflow-wrap: anywhere; }
.v9 .home-topic-company-quote footer { font-style: normal; font-size: 12px; color: #78716c; margin-top: 4px; }
.v9 .home-topic-company-quote a { color: #0f766e; }
/* #3179 (owner: "the youtube meeting to show up higher on the left and not cut off the bottom content"): on a short laptop
   screen the left column tightens (a smaller headline, a compact Start, closer gaps), so the hover card under the numbers
   card starts higher. Nothing is dropped: every row stays (#2630). */
@media (min-width: 768px) and (max-height: 1000px) {
  .v9 .home-stories { padding-top: 10px; }
  .v9 .home-story-headline { font-size: clamp(22px, min(2.5vw, 4vh), 36px); margin: 2px 0 4px; }
  .v9 .home-story-subhead { font-size: 15px; line-height: 1.4; }
  .v9 .home-story-basis { margin-top: 4px; }
  /* "How we counted" (closed) sits at the right of Start's row, not on a line of its own; open, it takes the full width. */
  .v9 .home-story-text > details.story-basis-more:not([open]) { float: right; margin: 16px 0 0 12px; }
  .v9 .home-story-actions { margin-top: 6px; padding-top: 4px; padding-bottom: calc(4px + env(safe-area-inset-bottom, 0px)); }
  .v9 a.home-story-start { padding: 7px 18px; font-size: 15px; }
  .v9 .map-kpi-slot { clear: both; }
  .v9 .map-kpi-slot:not(:empty) { margin-top: 6px; }
  /* The meeting counts: the first label has two columns' room, so each label holds one line. */
  .v9 [data-map-kpis="column"] [data-kpi="first"] { grid-column: span 2 / span 2; }
  .v9 [data-map-kpis="column"] [data-kpi-value] { font-size: 1.25rem; }
  .v9 [data-map-kpis="column"] [data-kpi-label] { margin-top: 2px; min-height: 0; -webkit-line-clamp: 1; line-clamp: 1; }
  .v9 [data-sides-kpi] { margin-top: 4px; padding-top: 3px; }
  .v9 .home-kpi-rows.is-grid { margin-top: 4px; padding-top: 3px; }
  .v9 .home-kpi-rows.is-grid .home-kpi-row { padding: 1px 0; }
  .v9 .home-kpi-whose { margin-bottom: 1px; }
  .v9 .map-card-slot .map-hover-card { margin-top: 6px; }
  .v9 .map-card-slot .qcard--mmq .qcard-mmq-top .qcard-media { flex-basis: 42%; width: 42%; }
}
@media (max-width: 860px) {
  .v9 .home-story-card, .v9 .home-story-card[data-scope-level] { grid-template-columns: minmax(0, 1fr); }
  .v9 .home-story-actions { flex-direction: column; }
  .v9 .home-story-actions a { display: block; width: 100%; box-sizing: border-box; }
}
/* #1690: on a phone the map follows the headline, so it is in the first screen; the paragraph of counts (subhead, basis,
   coverage), Start and the drill hint come after it. The text column's children join the card's own column (display:
   contents) and are ordered; Start stays sticky at the foot of the screen (the card is a flex column, not a grid). */
@media (max-width: 767px) {
  .v9 .home-story-card, .v9 .home-story-card[data-scope-level] { display: flex; flex-direction: column; align-items: stretch; gap: 10px; }
  .v9 .home-story-card .home-story-text, .v9 .home-story-card[data-scope-level] .home-story-text { display: contents; }
  .v9 .home-story-card .home-story-headline { margin-bottom: 0; }
  /* #2497: phone hero spacing, re-layout only: the map sits higher without losing a line. */
  .v9 .home-stories { padding-top: 12px; }
  .v9 .home-story-card, .v9 .home-story-card[data-scope-level] { gap: 6px; }
  .v9 .home-story-card .home-story-stepup { margin-bottom: 0; }
  .v9 .home-story-card .home-story-headline { margin-top: 0; line-height: 1.08; }
  /* #2499: the same 12px under the headline on every phone view: with the Back button it is already 12px, without it (the national view) the map title sat 6px under the headline. */
  .v9 .home-story-card:not(:has(.map-drill-bar)) > .home-story-map { margin-top: 6px; }
  .v9 .home-story-card .home-map-bar { min-height: 0; }
  /* The text fade on a topic switch (#1416, story-actions.css) is on .home-story-text, which draws nothing here: its children
     take the same animation, and none with reduced motion (the card crossfades instead), as there. */
  .v9 .home-story-card .home-story-text > * { animation: home-card-in 180ms ease-out; }
  /* The sticky Start sits over the paragraph as it scrolls: a solid backdrop the card's full width (the page's white), no
     fade, so no text shows beside or through it. The control inside keeps its own size. */
  .v9 .home-story-card .home-story-actions { width: 100%; box-sizing: border-box; margin-top: 0; padding-top: 12px; background: #fff; }
  /* #2471: Start sits right under the map (order), not stuck over it: it never covers map content as the page scrolls. */
  .v9 .home-story-card > .home-story-map { order: 1; }
  .v9 .home-story-card .home-story-text.is-rest > * { order: 3; }
  .v9 .home-story-card .home-story-text.is-rest > .home-story-actions { order: 2; position: static; }
  /* Round 39: the one context sentence sits with the headline, above the map, so it is not cut
     off under the key. Start stays directly under the map. */
  .v9 .home-story-card .home-story-text.is-rest > .home-story-subhead { order: 0; }
}
@media (max-width: 767px) and (prefers-reduced-motion: reduce) {
  .v9 .home-story-card .home-story-text > * { animation: none; }
}
@media (max-width: 760px) {
  .v9 .v9-main { padding-left: 16px !important; padding-right: 16px !important; }
  .v9 .v9-money-hook-text { min-width: 0 !important; }
  .v9 .v9-footer-inner { padding-left: 16px !important; padding-right: 16px !important; }
  .v9 .v9-money-hook { padding: 14px 16px !important; gap: 12px !important; flex-direction: column !important; align-items: stretch !important; }
  .v9 .v9-money-hook-cta { width: 100%; text-align: center; }
}
`

const TRUST_LINKS = [
  { to: '/how-it-works', label: 'How it works' },
  { to: '/how-it-works/sources', label: 'Where our information comes from' },
  { to: '/how-it-works/coverage', label: 'What we cover' },
  { to: '/how-it-works/ai', label: 'How we use AI' },
  { to: '/about#impact', label: 'Our aims' },
  { to: '/explore', label: 'Take action' },
  { to: '/corrections', label: 'Ask for a correction' },
]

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
  const [urlParams, setUrlParams] = useSearchParams()
  // National chosen in the header or the title (#1285): `?scope=national`, so a refresh, a deep link and the header agree.
  const urlNational = urlParams.get('scope') === 'national'
  const setUrlNational = useCallback(
    (on: boolean) =>
      setUrlParams(
        (prev) => {
          const n = new URLSearchParams(prev)
          if (on) n.set('scope', 'national')
          else n.delete('scope')
          // #2337: a level change resets the map's own drill (#2304), so the map follows the scope.
          n.delete(MAP_STATE_PARAM)
          return n
        },
        { replace: false, preventScrollReset: true },
      ),
    [setUrlParams],
  )
  const urlState = (urlParams.get('state') ?? '').trim().toUpperCase()
  const urlHasPlace = STATE_CODES.includes(urlState)
  // #2719: a state a topic map is drilled into (`map_state`) is the page's place while it lasts; the place before it (the
  // address's, else the saved one, else National) comes back when the drill ends. Another state drops the city.
  const drilledPlace = homeDrilledPlace(urlParams, location)
  const locState = drilledPlace ? drilledPlace.stateCode : urlHasPlace ? urlState : location?.state || undefined
  const locCity = drilledPlace ? drilledPlace.city || undefined : urlHasPlace ? (urlParams.get('city') ?? '').trim() || undefined : location?.city || undefined

  // ── Location level — City / State / National ──
  // Defaults to the most specific level the saved location supports, and resets to that
  // default whenever the saved location changes — unless the user has manually
  // picked a level (in the story title's place control).
  type Level = 'city' | 'state' | 'national'
  const naturalLevel = (): Level => (locCity ? 'city' : locState ? 'state' : 'national')
  const [level, setLevel] = useState<Level>(naturalLevel)
  const levelPicked = useRef(false)
  // A pick (here or in the header) saves the place and clears any carried ?state=&city= (usePlacePick); the scope then
  // falls back to the new place's natural level.
  const pickPlace = usePlacePick()
  // A pick re-derives the level for the new place even when the reader had picked one (pickTick re-runs the effect below
  // after the reset, whichever order the pick's renders land in).
  const [pickTick, setPickTick] = useState(0)
  useEffect(() => {
    const onPicked = () => {
      levelPicked.current = false
      setPickTick((t) => t + 1)
    }
    window.addEventListener(PLACE_PICKED_EVENT, onPicked)
    return () => window.removeEventListener(PLACE_PICKED_EVENT, onPicked)
  }, [])
  useDocumentTitle(null)
  useEffect(() => {
    // #2719: a drill is a visit; the level the page had comes back with the place when it ends.
    if (levelPicked.current || drilledPlace) return
    setLevel(locCity ? 'city' : locState ? 'state' : 'national')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [locCity, locState, pickTick, Boolean(drilledPlace)])
  // Leaving National from the header ("Use Tuscaloosa, AL") goes back to the place's own level.
  const wasNational = useRef(urlNational)
  useEffect(() => {
    if (wasNational.current && !urlNational) {
      levelPicked.current = false
      setLevel(locCity ? 'city' : locState ? 'state' : 'national')
    }
    wasNational.current = urlNational
  }, [urlNational, locCity, locState])
  const pickLevel = (v: Level) => {
    levelPicked.current = true
    setLevel(v)
    if ((v === 'national') !== urlNational) setUrlNational(v === 'national')
  }
  // The story title's place control (#1206): The United States sets the level to National (the saved place is kept, as
  // the level menu's National does); a state or city goes through the header's pick path, so the saved location, the
  // header label and the level (City / State, from the new place) move together.
  const applyTitlePlace = (code: string | null, pickedCity: string | null) => {
    if (!code) {
      pickLevel('national')
      return
    }
    pickPlace(
      pickedCity
        ? { state: code, city: pickedCity, county: '' }
        : { state: code, city: '', county: '', granularity: 'state' },
    )
  }

  // The active scope flows from `level` into every place-scoped query below.
  const effLevel: Level = drilledPlace ? (locCity ? 'city' : 'state') : urlNational ? 'national' : level
  const national = effLevel === 'national' || !locState
  const stateCode = national ? undefined : locState
  const city = effLevel === 'city' ? locCity : undefined
  const { live: homeTopics } = useTopicStories()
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

  // The place home shows goes through each door with the reader.
  const doorParams = new URLSearchParams()
  if (!national && stateCode) {
    doorParams.set('state', stateCode)
    if (city) doorParams.set('city', city)
  }
  const doorQuery = doorParams.toString() ? `?${doorParams}` : ''
  const town = homeTown(urlParams, location)

  // An old link to a section that now has its own page (#4138).
  const moved = movedHomeSection(routerLocation.hash, routerLocation.search)
  if (moved) return <Navigate to={moved} replace />

  return (
    <div className="v9 font-body" style={{ background: '#fafaf9', minHeight: '100vh', color: INK }}>
      <style>{FONTS}</style>

      {/* ── Shared header (identical to the search page) ── */}
      <SiteHeader homeTopics={{ stateCode, city, live: homeTopics }} />
      <AuthErrorBanner />

      <main id="main-content" tabIndex={-1} style={{ outline: 'none' }}>
      <HomeHero town={town} query={doorQuery} topics={homeTopics.map((t) => ({ slug: t.id, title: t.title }))} />
      <HomeDataStories stateCode={stateCode} city={city ?? null} onPlaceApply={applyTitlePlace} />

      <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '0 24px' }}>
        <div style={{ textAlign: 'center', margin: '6px 0 22px' }}>
          <HomeDoor to={`/stories${doorQuery}`} label="All data stories" />
        </div>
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
      </div>

      <section aria-labelledby="home-trust-h" style={{ background: '#fff', borderTop: '1px solid #e7e5e4' }} data-testid="home-trust">
        <div className="v9-main" style={{ maxWidth: 1180, margin: '0 auto', padding: '32px 24px 40px' }}>
          <h2 id="home-trust-h" className="font-display" style={{ fontSize: 24, fontWeight: 700, margin: 0, color: INK }}>
            How we know
          </h2>
          <p style={{ fontSize: 16, color: '#44403c', lineHeight: 1.5, margin: '8px 0 0', maxWidth: '46em' }}>
            We read public records: meeting videos, agendas, votes, budgets and nonprofit filings. We link to the
            records behind what we say. CommunityOne is a nonprofit, and the site is free.
          </p>
          <p data-neutral-line="" style={{ fontSize: 14, color: '#44403c', lineHeight: 1.5, margin: '8px 0 0', maxWidth: '46em' }}>
            {NEUTRAL_LINE}
          </p>
          <ul style={{ listStyle: 'none', margin: '12px 0 0', padding: 0, display: 'flex', flexWrap: 'wrap', gap: '4px 24px' }}>
            {TRUST_LINKS.map((l) => (
              <li key={l.to}>
                <Link to={l.to} className="v9-trust-link">
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>
      </main>
      <SiteFooter />
    </div>
  )
}

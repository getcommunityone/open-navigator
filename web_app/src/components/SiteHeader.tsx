import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { Bookmark, MapPin, ChevronDown, ChevronLeft, ChevronRight, UserRound } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { Link, useLocation, useMatch, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../api/places'
import { queryFormLocation } from '../utils/storyPath'
import { useAuth } from '../contexts/AuthContext'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { keepsWithAccount, markTownAsked, townAsked, townLabel, townStep } from '../contexts/accountTown'
import { useHomeOpensOnFeed } from '../hooks/useHomeOpensOnFeed'
import { useHotTopics } from '../hooks/useHotTopics'
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import { usePlacePick } from '../hooks/usePlacePick'
import { useMyTowns } from '../hooks/useMyTowns'
import { useGiveHref } from '../hooks/useGiveHref'
import { DATABRICKS_APP_URL, DATABRICKS_WORKSPACE_URL } from '../utils/adminPaths'
import { DATA_EXPLORER_ENTRY, mapsEntryHref } from '../utils/dataExplorerPaths'
import { DOCS_INTRO } from '../utils/docsLinks'
import { carriedPlace, headerPlaceLabel, headerPlaceState, newsletterArchiveHref, pagePlaceOf, searchStartQuery, SUBSCRIPTIONS_PATH, thisWeekHref } from '../utils/headerPlace'
import { askedStory, DEFAULT_STORY, scrollToStoryForTopic, showsTopicRow, withStory } from '../utils/homeTopic'
import { allTopicPills, headerRowPills, storyRow } from '../utils/hotTopics'
import { useTopicStories } from '../hooks/useTopicStories'
import { activeNavKey, isDataExplorerPath } from '../utils/navActive'
import { LIVE_STORIES, type LiveStory } from '../utils/storyNav'
import { SOUND_EVENT, readSoundSetting, writeSoundSetting } from '../utils/stanceSound'
import LocationPickerDialog from './LocationPickerDialog'
import PhoneNav from './PhoneNav'
import HeaderSearch from './HeaderSearch'
import AlertBell from './AlertBell'
import { ALERTS_PATH } from '../lib/siteAlerts'
import { SAVED_PATH, useSavedDecisions } from '../lib/savedDecisions'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import { storyHref } from '../utils/storyPath'
import { jumpToSection, searchScopeLabel, sectionSearchHref, townSearchPlace } from '../utils/searchSection'
import { useCurrentSection, type HomeSection } from '../hooks/useSectionReached'
import { PLAIN_NAMES } from '../utils/plainNames'
import { myTownsLabel, ownTown } from '../utils/myTowns'

/** Below this width the search and account buttons are compact. */
const PHONE_BREAKPOINT = 640

const menuBtn: CSSProperties = {
  display: 'block',
  width: '100%',
  textAlign: 'left',
  background: 'none',
  border: 'none',
  padding: '10px 12px',
  fontSize: 14,
  color: '#44403c',
  cursor: 'pointer',
  fontFamily: 'inherit',
  borderRadius: 8,
  textDecoration: 'none',
  boxSizing: 'border-box',
}

const menuSectionLabel: CSSProperties = {
  fontSize: 11,
  fontWeight: 700,
  letterSpacing: 0.4,
  color: '#a8a29e',
  padding: '8px 12px 2px',
  borderTop: '1px solid #f5f5f4',
  marginTop: 4,
}

const TEAL = '#0d9488'
const TEAL_DARK = '#0f766e'
const INK = '#1c1917'
const HEADER_LINE = '#e7e5e4'
const TEAL_TINT = 'rgba(13,148,136,0.08)'
const TEAL_BORDER = 'rgba(13,148,136,0.35)'

/** Scoped styles for the shared site header (`sh-*`, so the home page's own styles can't reach it). */
const HEADER_CSS = `
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700;800;900&family=Source+Sans+3:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');
.site-header { font-family: 'Source Sans 3', system-ui, sans-serif; background: #fff; border-bottom: 1px solid ${HEADER_LINE}; }
.site-header .font-display { font-family: 'Playfair Display', Georgia, serif; }
.site-header .font-mono-x { font-family: 'IBM Plex Mono', monospace; }
/* The parts are written in the order of the one row (#5532): name, tabs, search, town, account. From 1360 px they are that
   row, as in the prototypes; narrower, the search box needs the width, so the tabs and the town have a row of their
   own. On a phone the tabs are the bar at the bottom of the screen (PhoneNav.css). */
.site-header .sh-top { display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; grid-template-areas: 'brand search search actions' 'nav nav place place'; align-items: center; column-gap: 16px; row-gap: 5px; max-width: 1280px; margin: 0 auto; padding: 10px 20px 0; position: relative; z-index: 46; background: #fff; }
.site-header .sh-brand { grid-area: brand; }
.site-header .phone-nav { grid-area: nav; }
.site-header .sh-search, .site-header .sh-search-gap { grid-area: search; }
.site-header .sh-place-change { grid-area: place; justify-self: end; }
.site-header .sh-actions { grid-area: actions; }
.site-header .sh-brand { display: flex; align-items: center; gap: 10px; flex-shrink: 0; text-decoration: none; color: ${INK}; }
.site-header .sh-actions { display: flex; align-items: center; gap: 8px; flex: none; }
.site-header .sh-btn { display: inline-flex; align-items: center; justify-content: center; min-height: 40px; padding: 0 16px; border-radius: 10px; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; white-space: nowrap; text-decoration: none; }
/* Quiet words, as in the mockups (#5564): the search and the town come first. */
.site-header .sh-account-login { gap: 6px; min-height: 44px; padding: 0 10px; border: 0; background: transparent; color: ${INK}; }
.site-header .sh-account-login:hover, .site-header .sh-account-login[aria-expanded="true"] { background: ${TEAL_TINT}; }
/* Donate (#5564): useGiveHref picks the form (#5572). */
.site-header .sh-donate { display: inline-flex; align-items: center; flex: none; min-height: 44px; padding: 0 10px; border-radius: 10px; color: ${TEAL_DARK}; font-size: 14px; font-weight: 700; text-decoration: none; white-space: nowrap; }
.site-header .sh-donate:hover { background: ${TEAL_TINT}; text-decoration: underline; text-underline-offset: 4px; }
.site-header .sh-account-icon { display: none; }
/* Saved (#5500): the reader's saved decisions, one tap away, beside the account button. */
.site-header .sh-saved { position: relative; display: inline-flex; align-items: center; justify-content: center; gap: 6px; flex: none; min-height: 40px; padding: 0 12px; border: 1.5px solid #a8a29e; border-radius: 10px; background: #fff; color: ${INK}; font-size: 14px; font-weight: 700; text-decoration: none; white-space: nowrap; }
.site-header .sh-saved-count { min-width: 20px; padding: 0 6px; box-sizing: border-box; border-radius: 10px; background: ${TEAL_DARK}; color: #fff; font-size: 12px; font-weight: 700; line-height: 20px; text-align: center; }
.site-header .sh-saved:hover, .site-header .sh-saved[aria-current="page"] { border-color: ${TEAL_DARK}; background: ${TEAL_TINT}; }
.site-header .sh-profile { display: flex; align-items: center; gap: 8px; min-height: 40px; padding: 2px 0 2px 6px; border: 0; border-radius: 8px; background: transparent; color: #44403c; font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; }
.site-header .sh-profile:hover { background: ${TEAL_TINT}; }
.site-header .sh-profile-name { max-width: 10em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.site-header .sh-profile-avatar[data-initial]::before { content: attr(data-initial); }
.site-header .sh-profile-avatar { display: grid; place-items: center; flex: none; width: 34px; height: 34px; border: 2px solid ${TEAL}; border-radius: 50%; object-fit: cover; background: ${TEAL_DARK}; color: #fff; font-weight: 700; }
.site-header .sh-bell { position: relative; display: grid; place-items: center; flex: none; width: 44px; height: 44px; border-radius: 8px; color: #44403c; }
.site-header .sh-bell:hover { background: ${TEAL_TINT}; }
.site-header .sh-bell-count { position: absolute; top: 3px; right: 2px; min-width: 18px; height: 18px; padding: 0 4px; box-sizing: border-box; border-radius: 9px; background: #b91c1c; color: #fff; font-size: 11px; font-weight: 700; line-height: 18px; text-align: center; }
.site-header .sh-trend { display: flex; align-items: center; gap: 10px; max-width: 1280px; margin: 0 auto; padding: 8px 20px 10px; border-top: 1px solid ${HEADER_LINE}; overflow: hidden; }
.site-header .sh-trend-icon { flex: none; color: ${TEAL_DARK}; font-size: 14px; line-height: 1; }
.site-header .sh-trend-scroll { flex: 1; overflow-x: auto; overscroll-behavior-x: contain; scrollbar-width: none; min-width: 0; padding-bottom: 2px; scroll-snap-type: x proximity; }
.site-header .sh-trend-scroll::-webkit-scrollbar { display: none; }
.site-header .sh-trend-track { display: flex; align-items: center; gap: 8px; width: max-content; }
.site-header .sh-trend-arrows { display: flex; align-items: center; gap: 4px; flex: none; padding-left: 4px; }
.site-header .sh-trend-arrow { display: grid; place-items: center; width: 32px; height: 32px; padding: 0; border: 1px solid ${TEAL_BORDER}; border-radius: 999px; background: #fff; color: ${TEAL_DARK}; cursor: pointer; }
.site-header .sh-trend-arrow:hover:not(:disabled) { background: ${TEAL_TINT}; }
.site-header .sh-trend-arrow:disabled { opacity: 0.35; cursor: default; }
.site-header .sh-pill[data-clipped] { visibility: hidden; }
.site-header .sh-pill { scroll-snap-align: start; display: inline-flex; align-items: center; gap: 6px; flex: none; height: 32px; padding: 0 12px; border-radius: 999px; border: none; background: ${TEAL_TINT}; color: ${TEAL_DARK}; font: inherit; font-size: 13px; font-weight: 600; text-decoration: none; white-space: nowrap; cursor: pointer; }
.site-header .sh-pill:hover { background: rgba(13,148,136,0.16); color: ${TEAL_DARK}; }
.site-header .sh-pill[aria-current="true"] { background: ${TEAL_DARK}; color: #fff; font-weight: 700; }
.site-header .sh-pill-plus { font-size: 14px; font-weight: 500; color: ${TEAL_DARK}; }
.site-header button:focus-visible, .site-header a:focus-visible, .site-header select:focus-visible, .site-header input:focus-visible { outline: 2px solid ${TEAL_DARK}; outline-offset: 2px; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes sh-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes sh-drop { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: none; } }
@media (max-width: 1023px) {
  .site-header .sh-top { column-gap: 10px; padding-left: 12px; padding-right: 12px; }
  .site-header .sh-trend { padding-left: 12px; padding-right: 12px; }
}
/* A story with its own bar (#1764, #4774): while ScopeBar marks itself data-story-bar (it carries the place and topic
   controls), the site header leaves out its row of topic chips on both phone and desktop so the two bars don't double up.
   The rule follows the bar, not the address: a story's address with no story (still loading, failed, or mistyped) has no
   bar, and keeps the chips. */
body:has([data-story-bar]) .site-header .sh-trend { display: none; }
@media (max-width: 767px) {
  /* #4138: on a phone's home page the row showed one chip; the map's own title has the topic menu. */
  body:has(#data-stories) .site-header .sh-trend { display: none; }
}
@media (max-width: 760px) {
  .site-header .sh-account-login { padding: 0 10px; font-size: 13px; }
  .site-header .sh-profile-name { display: none; }
}
/* The search box (owner's design, 2026-12-26): a type on the left, the words, and a drop-down of types and suggestions. */
.site-header .sh-search { position: relative; display: flex; align-items: center; box-sizing: border-box; width: 100%; min-width: 0; max-width: 640px; height: 42px; margin: 0 auto; border: 1.5px solid ${TEAL_DARK}; border-radius: 999px; background: #fff; }
.site-header .sh-search:focus-within { box-shadow: 0 0 0 3px ${TEAL_BORDER}; }
.site-header .sh-search select { flex: none; height: 100%; padding: 0 8px 0 14px; border: 0; border-right: 1px solid #d6d3d1; border-radius: 999px 0 0 999px; background: #f0efea; color: ${INK}; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; }
.site-header .sh-search input { flex: 1; width: 0; min-width: 0; height: 100%; padding: 0 10px; border: 0; outline: 0; background: transparent; font: inherit; font-size: 15px; text-overflow: ellipsis; }
.site-header .sh-search > button { display: grid; place-items: center; flex: none; width: 42px; height: 100%; border: 0; border-radius: 0 999px 999px 0; background: transparent; color: ${INK}; cursor: pointer; }
.site-header .sh-search > [role="listbox"] { top: 100%; right: auto; width: max(100%, 440px); }
@media (max-width: 767px) {
  .site-header .sh-search select { max-width: 88px; padding-left: 10px; font-size: 13px; }
  /* On a phone the drop-down spans the screen, measured from the header row rather than the narrow box. */
  .site-header .sh-search { position: static; }
  .site-header .sh-search > [role="listbox"] { left: 8px; right: 8px; width: auto; }
}
/* The location button: beside the tabs on desktop, its own slim row on a phone (Home's header has none there, #5532). */
.site-header .sh-place-change { display: inline-flex; align-items: center; gap: 6px; min-width: 0; max-width: 100%; min-height: 36px; margin: 0 0 4px; padding: 0 14px; border: 1.5px solid ${TEAL_DARK}; border-radius: 999px; background: #fff; color: ${TEAL_DARK}; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; white-space: nowrap; }
.site-header .sh-place-change:hover { background: ${TEAL_TINT}; }
.site-header .sh-place-name { overflow: hidden; text-overflow: ellipsis; }
.site-header .sh-place-action { padding-left: 8px; border-left: 1px solid ${TEAL_BORDER}; text-decoration: underline; }
body:has(.story-bottombar) .site-header .sh-place-change { display: none; }
@media (max-width: 767px) {
  .site-header .sh-top { grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: 'brand search actions' 'place place place'; }
  .site-header .phone-nav { grid-area: auto; }
  .site-header .sh-place-change { justify-self: start; margin: 0 0 6px; }
  /* One row on Home: the town's name is in the place card, with Change town, which is in the account menu too. */
  .site-header .sh-top-home { grid-template-areas: 'brand search actions'; }
  .site-header .sh-top-home .sh-place-change { display: none; }
}
@media (min-width: 1360px) {
  .site-header .sh-top { grid-template-columns: auto auto minmax(0, 1fr) auto auto; grid-template-areas: 'brand nav search place actions'; max-width: 1400px; padding-top: 0; }
  .site-header .sh-place-change { margin: 0; }
  .site-header .sh-trend { max-width: 1400px; }
}
/* How it works, Search and the four pages are also in the account menu: a story hides the bottom bar (#4138).
   Two columns as wide as their names, and a name never breaks (#5512). */
.site-header .sh-dd-navs { display: grid; grid-template-columns: auto auto; justify-content: start; }
.site-header .sh-dd-nav { white-space: nowrap; }
.site-header .sh-dd-sep { display: block; height: 1px; margin: 4px 6px; background: #f5f5f4; }
/* The header stays put when the page scrolls, so a menu taller than the screen would hide its last items. It stops
   above the bottom of the screen and the phone's bar, and scrolls inside itself (#5512). 68px: the menu's lowest top (60) and 8 px of room (#5516). */
.site-header .sh-dd-menu { max-height: calc(100dvh - 68px - var(--phone-nav-height, 0px)); overflow-y: auto; overscroll-behavior: contain; }
@media (max-width: ${PHONE_BREAKPOINT - 1}px) {
  .site-header .sh-top { column-gap: 8px; }
  .site-header .sh-brand-text { display: none; }
  /* Home's search box is in the band below (#5484), so the header has room for the site's name there. */
  .site-header .sh-top-home .sh-brand-text { display: block; }
  .site-header .sh-account-label, .site-header .sh-account-caret { display: none; }
  .site-header .sh-account-icon { display: block; }
  .site-header .sh-account-login { width: 40px; padding: 0; }
  /* Saved on a phone (#5500): the bookmark alone, a 44 px target. Only Home's header has it there (see below). */
  .site-header .sh-saved { width: 44px; min-height: 44px; padding: 0; }
  .site-header .sh-saved-label { display: none; }
  .site-header .sh-saved-count { position: absolute; top: -4px; right: -4px; }
  /* With Saved, the 44 px buttons set the row's height, so there is little padding under them. Above them there is room
     from the edge of the screen (#5516). The account button beside Saved is the same size there. */
  .site-header .sh-top-home { padding-top: 8px; padding-bottom: 8px; }
  .site-header .sh-top-home .sh-account-login { width: 44px; min-height: 44px; }
}
/* Home's header has room for the words on most phones (#5532): "Sign in", with "Register" from 640 px. */
.site-header .sh-account-short { display: none; }
@media (min-width: 360px) and (max-width: ${PHONE_BREAKPOINT - 1}px) {
  .site-header .sh-top-home .sh-account-login { width: auto; padding: 0 6px; }
  .site-header .sh-top-home .sh-account-short { display: inline; }
  .site-header .sh-top-home .sh-donate { padding: 0 6px; }
  .site-header .sh-top-home .sh-account-icon { display: none; }
}
/* Saved beside a search box (#5500): only from 1024 px, where the box keeps its width. Narrower than that the box
   needs the room (at 640 px the link left 73 px to type in), and Saved decisions is in the account menu. Home's
   header has no search box, so it has the link at every width. */
@media (max-width: 1023px) {
  .site-header .sh-top:not(.sh-top-home) .sh-saved { display: none; }
  .site-header .sh-top:not(.sh-top-home) .sh-donate { display: none; }
}
/* One row with a search box: the box needs the width (#5564), so Saved is its bookmark and the account is "Sign in". */
@media (min-width: 1360px) {
  .site-header .sh-top:not(.sh-top-home) :is(.sh-saved-label, .sh-account-label) { display: none; }
  .site-header .sh-top:not(.sh-top-home) .sh-account-short { display: inline; }
}
/* Donate leaves a narrow phone's header first (#5564): it is in the menu and the footer too. */
@media (max-width: 374px) {
  .site-header .sh-donate { display: none; }
}
/* A signed-in reader on a narrow phone has the bell, Saved and the profile button: the site's name gives way. */
@media (max-width: 399px) {
  .site-header .sh-top-home:has(.sh-bell) .sh-brand-text { display: none; }
}
`


/**
 * The single, shared top navigation header used by both the home page and the global Layout (search page and every
 * other route). Edit this one place to change the header everywhere.
 */
interface HomeTopicScope {
  stateCode?: string
  city?: string
  live: LiveStory[]
}

const SIGN_IN_ORDER = ['google', 'facebook', 'github', 'huggingface'] as const

export default function SiteHeader({ homeTopics }: { homeTopics?: HomeTopicScope }) {
  const navigate = useNavigate()
  const location = useLocation()
  const { location: savedLocation, setLocation: saveTown } = useLocationContext()
  const pickPlace = usePlacePick()
  const savedCount = useSavedDecisions().length
  const giveHref = useGiveHref()
  const [pickerOpen, setPickerOpen] = useState(false)
  const [showLoginMenu, setShowLoginMenu] = useState(false)
  // Story sound (#1017): on a story, the account dropdown carries the switch at every width (it was in the phone menu
  // until #1566). Settings has the same switch.
  const [soundOn, setSoundOn] = useState(() => readSoundSetting())
  useEffect(() => {
    const on = (e: Event) => setSoundOn(Boolean((e as CustomEvent<boolean>).detail))
    window.addEventListener(SOUND_EVENT, on)
    return () => window.removeEventListener(SOUND_EVENT, on)
  }, [])
  const { user, isAuthenticated, login, logout, isLoading: authLoading } = useAuth()
  // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=, so the header names the story's place.
  const searchParams = useMemo(() => queryFormLocation(location.pathname, location.search).search, [location.pathname, location.search])
  // The place the header names (#1191): the URL's ?state=&city=, else the saved location. Never a hard-coded place.
  // On a scope-aware page it names the page's actual scope (#1205): the URL's place, or National (offering the saved town
  // in one click). On home and other pages it names the reader's town.
  // A town page and its weekly edition name their town by id: the header names that town (release review 2026-12-18).
  // Same query key as TownLayout, so on a town page this is the place it already loaded.
  const townMatch = useMatch('/jurisdiction/:jurisdictionId/*')
  const weekMatch = useMatch('/this-week/:jurisdictionId/*')
  const pageJurisdictionId = townMatch?.params.jurisdictionId ?? weekMatch?.params.jurisdictionId
  const pagePlaceQuery = useQuery({
    queryKey: ['place', pageJurisdictionId],
    queryFn: () => fetchPlace({ jurisdictionId: pageJurisdictionId! }),
    enabled: Boolean(pageJurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const pagePlace = pageJurisdictionId ? pagePlaceOf(pagePlaceQuery.data) : null
  const placeState = headerPlaceState(location.pathname, searchParams, savedLocation, pagePlace)
  const placeLabel = headerPlaceLabel(
    placeState.kind === 'scoped' || placeState.kind === 'town' ? placeState.place : placeState.kind === 'national-saved' ? placeState.saved : null,
  )
  // The row's topics and order are national and fixed (#1800, owner 2026-12-04): they do not change when the reader picks
  // a place, so the row does not reshuffle on a drill-down.
  // Every topic with a story (the data center story and the curated topic stories), not only the catalog's handful.
  const topicStories = useTopicStories()
  const storyList = homeTopics?.live ?? (topicStories.live.length ? topicStories.live : LIVE_STORIES)
  const { yoy: nationalYoy } = useHotTopics(storyList, null, null)
  // Every topic, not only the rising or heated ones (#1800): the row ranks them all by national meetings.
  // Stories only, so every chip opens a story; education is left for a section of its own.
  const trendPills = useMemo(() => storyRow(allTopicPills(storyList, nationalYoy)), [storyList, nationalYoy])
  const storyRoute = useMatch('/stories/:storyId/:stateSlug?')
  const currentTopic = homeTopics ? (askedStory(searchParams) ?? undefined) : storyRoute?.params.storyId
  const rowPills = useMemo(() => headerRowPills(trendPills, DEFAULT_STORY, currentTopic), [trendPills, currentTopic])
  const trendScroll = useRef<HTMLDivElement>(null)
  const trendTrack = useRef<HTMLDivElement>(null)
  const [trendEdges, setTrendEdges] = useState({ back: false, next: false })
  const reducedMotion = usePrefersReducedMotion()
  const hasTrendPills = rowPills.length > 0 && showsTopicRow(location.pathname) && (location.pathname !== '/' || Boolean(homeTopics))
  useLayoutEffect(() => {
    const scroll = trendScroll.current
    const track = trendTrack.current
    if (!scroll || !track) return
    const updateEdges = () => {
      const back = scroll.scrollLeft > 1
      const next = scroll.scrollLeft + scroll.clientWidth < scroll.scrollWidth - 1
      setTrendEdges((old) => old.back === back && old.next === next ? old : { back, next })
      // #2518: the row clips on a chip boundary: a chip cut by either edge is hidden whole until it scrolls fully in.
      const view = scroll.getBoundingClientRect()
      track.querySelectorAll<HTMLElement>('.sh-pill').forEach((el) => {
        const r = el.getBoundingClientRect()
        const cut = view.width > 0 && (r.left < view.left - 0.5 || r.right > view.right + 0.5)
        if (cut) el.setAttribute('data-clipped', '')
        else el.removeAttribute('data-clipped')
      })
    }
    const revealSelected = () => {
      const selected = track.querySelector('[aria-current="true"]')
      if (selected) {
        const viewport = scroll.getBoundingClientRect()
        const pill = selected.getBoundingClientRect()
        // Align any clipped pill to its start snap point (scroll-snap-align: start) so CSS
        // scroll-snap-type: x proximity never snaps scrollLeft back to an earlier pill and
        // leaves the selected pill clipped, and repeated ResizeObserver runs stay idempotent (#1567).
        if (pill.left < viewport.left || pill.right > viewport.right) {
          scroll.scrollLeft += Math.floor(pill.left - viewport.left)
        }
      }
      updateEdges()
    }
    const observer = new ResizeObserver(revealSelected)
    observer.observe(scroll)
    observer.observe(track)
    scroll.addEventListener('scroll', updateEdges, { passive: true })
    revealSelected()
    return () => {
      observer.disconnect()
      scroll.removeEventListener('scroll', updateEdges)
    }
  }, [rowPills, currentTopic, hasTrendPills])
  const scrollTopics = (direction: -1 | 1) => {
    const scroll = trendScroll.current
    scroll?.scrollBy({ left: direction * scroll.clientWidth * 0.8, behavior: reducedMotion ? 'auto' : 'smooth' })
  }
  // A route change closes the account menu.
  useEffect(() => {
    setShowLoginMenu(false)
  }, [location.pathname, location.search])

  const openPicker = () => {
    setShowLoginMenu(false)
    setPickerOpen(true)
  }
  // #5514: a person who has just signed in, on an account with no town, is asked for one: to pick it, or to keep the
  // one this browser already has. The picker opens by itself once per browser, and nothing is saved to the account
  // until the person answers. "Not now" or Close leaves the header's own "Choose your town".
  const [welcomePicker, setWelcomePicker] = useState(false)
  const closePicker = useCallback(() => {
    setPickerOpen(false)
    setWelcomePicker(false)
  }, [])
  useEffect(() => {
    if (authLoading) return
    if (townStep({ signedIn: isAuthenticated, user, saved: savedLocation, asked: townAsked() }) === 'none') return
    markTownAsked()
    setShowLoginMenu(false)
    setWelcomePicker(true)
    setPickerOpen(true)
  }, [authLoading, isAuthenticated, user, savedLocation])
  // The picker closes itself once the account has the town, and stays open with a line when the save fails.
  const keepTown = () => (savedLocation ? saveTown(savedLocation, { withAccount: true }) : Promise.resolve(true))
  // A story's "What you can do" screen asks the header to open the same "Find your town" picker (#1692).
  useEffect(() => {
    const open = () => {
      setShowLoginMenu(false)
      setPickerOpen(true)
    }
    window.addEventListener(OPEN_FIND_TOWN_EVENT, open)
    return () => window.removeEventListener(OPEN_FIND_TOWN_EVENT, open)
  }, [])
  // Publish the header's real height (it grows a row on phones, #1566) so in-page jumps land just below it.
  const headerRef = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    const el = headerRef.current
    if (!el) return
    const root = document.documentElement
    const update = () => root.style.setProperty('--site-header-h', `${Math.round(el.getBoundingClientRect().height)}px`)
    const observer = new ResizeObserver(update)
    observer.observe(el)
    update()
    return () => observer.disconnect()
  }, [])

  // The place in the address (?state=&city=) travels with every tab (CLAUDE.md: filters carry over across navigation).
  // #2719: on home, a state the topic map is drilled into is the page's place, so it travels too.
  const carriedQuery = (): string => {
    const q = new URLSearchParams()
    const place = carriedPlace(location.pathname, searchParams)
    if (place) {
      q.set('state', place.state)
      if (place.city) q.set('city', place.city)
    }
    return q.toString() ? `?${q}` : ''
  }

  // Impact moved to the footer's Site links (#1191). Chat & Contact lives in the account menu and the footer (#952).
  const active = activeNavKey(location.pathname)
  const reached = useCurrentSection(location.pathname)
  const goHome = () => {
    setShowLoginMenu(false)
    // Home keeps the chosen place (#1341): the mark from a story or Places goes to /?state=&city= (or ?scope=national).
    const onCleanHome = location.pathname === '/' && !location.hash && !location.search
    if (location.pathname !== '/') {
      const next = carriedQuery()
      const national = searchParams.get('scope') === 'national'
      // ScrollToTop opens home at its top. Scrolling here first would be saved as the reader's place on the page they
      // are leaving, and Back would no longer return them to it (#5496).
      navigate(`/${next || (national ? '?scope=national' : '')}`)
    } else {
      if (!onCleanHome && location.hash) navigate({ pathname: '/', search: location.search })
      window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
    }
    window.dispatchEvent(new CustomEvent('open-navigator:go-home'))
  }
  const carried = carriedQuery()
  const homeHref = `/${carried || (searchParams.get('scope') === 'national' ? '?scope=national' : '')}`
  // On a topic's page a search with no words of its own starts on that topic (#5252).
  const pageTopicId = topicStories.topics?.find((t) => t.query_id === storyRoute?.params.storyId)?.topic_id
  const searchHref = (term: string) => {
    const params = new URLSearchParams(searchStartQuery(placeState))
    if (term) params.set('q', term)
    const query = params.toString()
    return query ? `/search?${query}` : '/search'
  }
  /** A plain left click runs `run` in place; a modified or middle click opens the link's href as the browser would. */
  const onNavClick = (run: () => void) => (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    run()
  }

  // Feed, My Town and Maps are pages; How it works and Search are sections under the feed (#5385).
  const onHome = location.pathname === '/'
  // Home's own picture card has the search box; a reader whose Home opens on the feed has it here (#5532).
  const searchOnPage = !useHomeOpensOnFeed() && onHome
  const elsewhere: HomeSection | null = location.pathname.startsWith('/how-it-works')
    ? 'how-it-works'
    : active === 'search' ? 'search' : active === 'reels' ? 'reels' : active === 'places' ? 'town' : active === 'maps' || active === 'stories' ? 'maps' : null
  const currentSection: HomeSection | null = onHome ? (reached ?? 'feed') : elsewhere
  // My Town opens the reader's own town, whatever the page is about (#5524). With none chosen it opens the town the page
  // or its address names (#5385).
  const townName = myTownsLabel(useMyTowns().towns.length)
  const pageTown = pagePlace?.city ? pagePlace : null
  const townQuery = ownTown(savedLocation) ? '' : pageTown ? `?${new URLSearchParams({ state: pageTown.stateCode, city: pageTown.city! })}` : carried
  const sectionHref = (section: HomeSection) =>
    section === 'feed'
      ? homeHref
      : section === 'reels'
        ? '/reels'
      : section === 'town'
        ? `/your-town${townQuery}`
        : section === 'maps'
          // Maps opens the map itself (#5505), on the reader's own state (#5597); the page of story cards, `/maps`, is one
          // press from it.
          ? mapsEntryHref(savedLocation)
          : section === 'search'
            ? sectionSearchHref(location.pathname, location.search, searchStartQuery(placeState))
            : `/${carried}#${section}`
  /** Glide to the search section: the mark tells a section already on screen to move there again. */
  const openSearch = () => {
    const href = sectionHref('search')
    navigate(href, { replace: href === `${location.pathname}${location.search}${location.hash}`, state: { searchJump: Date.now() } })
  }
  const goSection = (section: HomeSection) => onNavClick(() => {
    setShowLoginMenu(false)
    if (section === 'feed') return goHome()
    if (section === 'reels' || section === 'town' || section === 'maps') {
      const href = sectionHref(section)
      navigate(href)
      // A tap on the tab of the page the reader is on goes to its top, as Home's does (#5496). Another page is opened
      // at its top by ScrollToTop; scrolling here first would be saved as the reader's place on the page they left.
      if (href.split(/[?#]/)[0] === location.pathname) window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
      return
    }
    if (section === 'search') return openSearch()
    const el = onHome ? document.getElementById(section) : null
    navigate(onHome ? `/${location.search}#${section}` : sectionHref(section), { replace: onHome })
    jumpToSection(el)
  })
  const nav = { current: currentSection, href: sectionHref, go: goSection, townName }
  // The box searches what is being read: the country from National, the reader's place from My Town and elsewhere.
  // A story opened for a place names that place, so its search keeps it (#5252).
  const headerPlaceNow = placeState.kind === 'scoped' || placeState.kind === 'town' ? placeState.place : null
  const searchPlace =
    currentSection === 'maps' && !pageTown && !storyRoute
      ? {}
      : pageTown
        ? townSearchPlace({ stateCode: pageTown.stateCode, name: pageTown.city! }, pagePlaceQuery.data)
        : headerPlaceNow
          ? { stateCode: headerPlaceNow.stateCode, city: headerPlaceNow.city ?? '', label: searchScopeLabel(headerPlaceNow.stateCode, headerPlaceNow.city ?? '') }
          : {}

  const userName = user ? user.full_name || user.username || user.email.split('@')[0] : ''
  const onDataExplorer = isDataExplorerPath(location.pathname)

  /** Data explorer sits in its own separated section of the profile/account menu, not the main nav (#672). */
  const dataExplorerSection = (style: CSSProperties, done: () => void) => (
    <>
      <div style={menuSectionLabel}>Explore</div>
      <button
        type="button"
        aria-current={onDataExplorer ? 'page' : undefined}
        style={{
          ...style,
          fontWeight: onDataExplorer ? 700 : 600,
          color: TEAL_DARK,
          background: onDataExplorer ? TEAL_TINT : 'none',
        }}
        onClick={() => { done(); navigate(DATA_EXPLORER_ENTRY) }}
      >
        {PLAIN_NAMES.explore}
      </button>
      <button type="button" style={{ ...style, fontWeight: 600, color: TEAL_DARK }} onClick={() => { done(); navigate(`/what-people-say${carriedQuery()}`) }}>What people are talking about</button>
    </>
  )

  /** The weekly newsletter's past issues and the email and alert switches (#4130, owner), signed in or out, and the
   *  decisions saved on this device (#5475). */
  const stayInformedSection = (style: CSSProperties, done: () => void) => (
    <>
      <div style={menuSectionLabel}>Stay informed</div>
      <button type="button" style={style} onClick={() => { done(); navigate(ALERTS_PATH) }}>Your alerts</button>
      <button type="button" style={style} onClick={() => { done(); navigate(SAVED_PATH) }}>Saved decisions</button>
      <button type="button" style={style} onClick={() => { done(); navigate(newsletterArchiveHref(placeState)) }}>Past newsletters</button>
      <button type="button" style={style} onClick={() => { done(); navigate(SUBSCRIPTIONS_PATH) }}>Newsletter and alerts</button>
      <a href={giveHref} target="_blank" rel="noopener noreferrer" style={style} onClick={done}>Donate ↗</a>
    </>
  )

  /** The signed-in account's links in the account dropdown. */
  const accountLinks = (style: CSSProperties, done: () => void) =>
    user ? (
      <>
        <button type="button" style={style} onClick={() => { done(); navigate('/profile') }}>My Profile</button>
        <button type="button" style={style} onClick={() => { done(); navigate('/settings?section=account&tab=profile') }}>Settings</button>
        <button type="button" style={style} onClick={() => { done(); navigate('/chat') }}>Chat & Contact</button>
        <a href={DOCS_INTRO} target="_blank" rel="noopener noreferrer" style={style} onClick={done}>Documentation ↗</a>
        {stayInformedSection(style, done)}
        {dataExplorerSection(style, done)}
        {user.is_admin && (
          <>
            <div style={menuSectionLabel}>Databricks</div>
            <a href={DATABRICKS_WORKSPACE_URL} target="_blank" rel="noopener noreferrer" style={style} onClick={done}>Workspace ↗</a>
            <a href={DATABRICKS_APP_URL} target="_blank" rel="noopener noreferrer" style={style} onClick={done}>App ↗</a>
          </>
        )}
        <div style={{ borderTop: '1px solid #f5f5f4', marginTop: 4, paddingTop: 4 }}>
          <button type="button" style={{ ...style, color: '#dc2626', fontWeight: 600 }} onClick={() => { done(); logout() }}>Sign out</button>
        </div>
      </>
    ) : null
  /** The account menu leads with the site links: the bottom bar's four, How it works and Search. */
  const phoneNav = (
    <>
      <div className="sh-dd-navs">
        {([['feed', 'Home'], ['reels', 'Reels'], ['town', townName], ['maps', 'Maps'], ['how-it-works', 'How it works'], ['search', 'Search']] as const).map(([section, label]) => (
          <a
            key={section}
            href={sectionHref(section)}
            className="sh-dd-nav"
            aria-current={currentSection === section ? 'page' : undefined}
            style={{ ...menuBtn, display: undefined, width: undefined, fontWeight: 600, color: currentSection === section ? TEAL_DARK : menuBtn.color }}
            onClick={goSection(section)}
          >
            {label}
          </a>
        ))}
      </div>
      {headerPlaceLabel(placeState.kind === 'scoped' || placeState.kind === 'town' ? placeState.place : null) && (
        <button type="button" style={{ ...menuBtn, fontWeight: 600 }} onClick={openPicker}>
          Change town
        </button>
      )}
      <div className="sh-dd-sep" aria-hidden="true" />
    </>
  )
  const onStory = location.pathname.startsWith('/stories/')
  const soundItem = onStory ? (
    <button type="button" role="switch" aria-checked={soundOn} style={menuBtn} onClick={() => writeSoundSetting(!soundOn)}>
      Story sound: {soundOn ? 'On' : 'Off'}
    </button>
  ) : null
  // #4086: only the sign-in methods set up on this site.
  const providers = useOfferedProviders(SIGN_IN_ORDER, (p) => p)
  const providerName = (p: (typeof SIGN_IN_ORDER)[number]) => (p === 'huggingface' ? 'HuggingFace' : p)

  return (
    <>
    <header ref={headerRef} className="site-header" style={{ position: 'sticky', top: 0, zIndex: 50 }}>
      <style>{HEADER_CSS}</style>
      {/* The nonprofit line is not in the header (#5516): Home draws it in a pale strip right under it (MissionStrip). */}
      <div className={searchOnPage ? 'sh-top sh-top-home' : 'sh-top'}>
        <Link to={homeHref} onClick={onNavClick(goHome)} aria-label="C1, CommunityOne Navigator home" data-testid="header-home-link" className="sh-brand">
          {/* #4392: the name starts with what a phone shows, the C1 badge, so voice control can say it (WCAG 2.5.3). */}
          {/* #3287: circular C1 badge is part of the full brand mark on desktop and mobile alike. */}
          <div
            className="font-mono-x"
            aria-hidden="true"
            style={{ width: 34, height: 34, borderRadius: '50%', border: `2px solid ${TEAL}`, display: 'grid', placeItems: 'center', fontWeight: 700, color: TEAL_DARK, fontSize: 13 }}
          >
            C1
          </div>{' '}
          <div className="sh-brand-text">
            {/* Owner, #4244: one name on two lines, "CommunityOne Navigator". Never "Open Navigator". */}
            <div className="font-display" style={{ fontSize: 18, fontWeight: 700, lineHeight: 1.05, letterSpacing: '-0.02em' }}>
              CommunityOne
            </div>{' '}
            <div className="sh-brand-sub" style={{ fontSize: 12, fontWeight: 600, color: '#57534e', letterSpacing: '0.02em' }}>
              Navigator
            </div>
          </div>
        </Link>

        {/* Inside the header so desktop shows it as top tabs; on a phone the CSS pins it to the bottom. */}
        <PhoneNav {...nav} />

        {/* Home draws this box in the picture card at the top of the page, so Home has one search box (#5484). */}
        {searchOnPage ? <div className="sh-search-gap" data-testid="header-no-search" aria-hidden="true" /> : <HeaderSearch place={searchPlace} topicId={pageTopicId} />}

        {/* Owner, 2026-12-26: an obvious way to change location, on every page and every screen. */}
        <button type="button" className="sh-place-change" data-testid="header-change-location" onClick={openPicker}>
          <MapPin size={16} aria-hidden="true" />
          <span className="sh-place-name">{placeLabel || 'Choose your town'}</span>
          {placeLabel && <span className="sh-place-action">Change</span>}
        </button>

        <div className="sh-actions">
          <a href={giveHref} target="_blank" rel="noopener noreferrer" className="sh-donate" data-testid="header-donate-link">
            Donate
          </a>
          {/* Saved (#5500): the list is kept on the device, so the link is there signed in or out. The name holds the
              word shown, so voice control can say it (WCAG 2.5.3). */}
          <Link
            to={SAVED_PATH}
            className="sh-saved"
            data-testid="header-saved-link"
            aria-label={savedCount > 0 ? `Saved decisions, ${savedCount}` : 'Saved decisions'}
            aria-current={`${location.pathname}${location.search}` === SAVED_PATH ? 'page' : undefined}
          >
            <Bookmark size={18} aria-hidden="true" />
            <span className="sh-saved-label">Saved</span>
            {savedCount > 0 && <span className="sh-saved-count" data-testid="header-saved-count" aria-hidden="true">{savedCount}</span>}
          </Link>
          {authLoading ? (
            <div style={{ width: 34, height: 34, borderRadius: '50%', border: `3px solid #e7e5e4`, borderTopColor: TEAL, animation: 'spin 0.8s linear infinite' }} />
          ) : isAuthenticated && user ? (
            <>
            <AlertBell userId={user.id} />
            <div style={{ position: 'relative' }}>
              <button
                type="button"
                className="sh-profile"
                aria-label={`Profile menu for ${userName}`}
                aria-expanded={showLoginMenu}
                onClick={() => setShowLoginMenu(!showLoginMenu)}
              >
                <span className="sh-profile-name">{userName}</span>
                {user.avatar_url ? (
                  <img src={user.avatar_url} className="sh-profile-avatar" alt="" referrerPolicy="no-referrer" />
                ) : (
                  // The letter is drawn by the stylesheet: as text it would be part of the button's words, which its label doesn't say (WCAG 2.5.3).
                  <span className="sh-profile-avatar" aria-hidden="true" data-initial={userName.charAt(0).toUpperCase()} />
                )}
              </button>
              {showLoginMenu && (
                <div className="sh-dd-menu" style={{ position: 'absolute', right: 0, top: '100%', marginTop: 8, width: 220, background: '#fff', border: '1px solid #e7e5e4', borderRadius: 12, boxShadow: '0 16px 32px rgba(28,25,23,0.12)', padding: 6, zIndex: 60 }}>
                  {phoneNav}
                  {soundItem}
                  {accountLinks(menuBtn, () => setShowLoginMenu(false))}
                </div>
              )}
            </div>
            </>
          ) : (
            <div style={{ position: 'relative' }}>
              <button
                type="button"
                className="sh-btn sh-account-login"
                aria-label="Sign in / Register"
                aria-expanded={showLoginMenu}
                onClick={() => setShowLoginMenu(!showLoginMenu)}
              >
                <span className="sh-account-label">Sign in / Register</span>
                <span className="sh-account-short" aria-hidden="true">Sign in</span>
                <ChevronDown size={14} className="sh-account-caret" aria-hidden="true" />
                <UserRound size={18} className="sh-account-icon" aria-hidden="true" />
              </button>
              {showLoginMenu && (
                <div className="sh-dd-menu" style={{ position: 'absolute', right: 0, top: '100%', marginTop: 8, width: 220, background: '#fff', border: '1px solid #e7e5e4', borderRadius: 12, boxShadow: '0 16px 32px rgba(28,25,23,0.12)', padding: 8, zIndex: 60 }}>
                  {phoneNav}
                  <button type="button" onClick={() => { setShowLoginMenu(false); navigate('/chat') }} style={menuBtn}>
                    Chat & Contact
                  </button>
                  {soundItem}
                  {stayInformedSection(menuBtn, () => setShowLoginMenu(false))}
                  {dataExplorerSection(menuBtn, () => setShowLoginMenu(false))}
                  <div style={{ fontSize: 12, fontWeight: 600, color: '#78716c', padding: '8px 8px 8px', borderTop: '1px solid #f5f5f4', marginTop: 4 }}>Sign in with:</div>
                  {providers.map((provider) => (
                    <button
                      key={provider}
                      type="button"
                      onClick={() => { setShowLoginMenu(false); login(provider) }}
                      style={{ ...menuBtn, fontWeight: 600, textTransform: 'capitalize' }}
                    >
                      {providerName(provider)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {hasTrendPills && (
        <div className="sh-trend" aria-label="Trending topics">
          <div className="sh-trend-scroll" ref={trendScroll}>
            <div className="sh-trend-track" ref={trendTrack}>
              {rowPills.map((pill) => {
                const href = homeTopics
                  ? { pathname: '/', search: withStory(searchParams, pill.id).toString() }
                  : pill.live ? storyHref(pill.id, null, carried) : searchHref(pill.title)
                return (
                  <Link
                    key={pill.id}
                    to={href}
                    className="sh-pill"
                    aria-current={currentTopic === pill.id ? true : undefined}
                    preventScrollReset
                    onClick={homeTopics ? () => scrollToStoryForTopic(document, reducedMotion) : undefined}
                  >
                    {pill.title}
                    {!homeTopics && <span className="sh-pill-plus" aria-hidden="true">+</span>}
                  </Link>
                )
              })}
            </div>
          </div>
          <div className="sh-trend-arrows">
            <button type="button" className="sh-trend-arrow" aria-label="Previous topics" disabled={!trendEdges.back} onClick={() => scrollTopics(-1)}>
              <ChevronLeft size={18} aria-hidden="true" />
            </button>
            <button type="button" className="sh-trend-arrow" aria-label="More topics" disabled={!trendEdges.next} onClick={() => scrollTopics(1)}>
              <ChevronRight size={18} aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      <LocationPickerDialog
        open={pickerOpen}
        onClose={closePicker}
        welcome={welcomePicker}
        onKeep={keepTown}
        current={welcomePicker ? townLabel(savedLocation) : placeLabel}
        // A town looked up in the picker is the person's town, so the account keeps it; so is any pick that answers
        // the welcome. A saved place opened from the plain picker is a visit: the account's town stays.
        onPicked={(loc, how) => pickPlace(loc, { withAccount: keepsWithAccount(how, welcomePicker) })}
        thisWeekHref={thisWeekHref(placeState)}
        currentPlace={placeState.kind === 'scoped' || placeState.kind === 'town' ? placeState.place : placeState.kind === 'national-saved' ? placeState.saved : null}
      />
    </header>
    </>
  )
}

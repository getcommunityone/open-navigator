import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { ChevronDown, ChevronLeft, ChevronRight, Search, SlidersHorizontal, UserRound } from 'lucide-react'
import HeaderPlaceScope from './HeaderPlaceScope'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent } from 'react'
import { Link, useLocation, useMatch, useNavigate } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useAuth } from '../contexts/AuthContext'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { useHotTopics } from '../hooks/useHotTopics'
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import { usePlacePick } from '../hooks/usePlacePick'
import { DATABRICKS_APP_URL, DATABRICKS_WORKSPACE_URL } from '../utils/adminPaths'
import { DATA_EXPLORER_MAP_BASE } from '../utils/dataExplorerPaths'
import { DOCS_INTRO } from '../utils/docsLinks'
import { carriedPlace, headerPlaceLabel, headerPlaceState, newsletterArchiveHref, SUBSCRIPTIONS_PATH, thisWeekHref } from '../utils/headerPlace'
import { askedStory, DEFAULT_STORY, scrollToTopForTopic, withStory } from '../utils/homeTopic'
import { allTopicPills, headerRowPills, storyRow } from '../utils/hotTopics'
import { useTopicStories } from '../hooks/useTopicStories'
import { activeNavKey, isDataExplorerPath, searchFiltersTarget, type NavKey } from '../utils/navActive'
import { LIVE_STORIES, type LiveStory } from '../utils/storyNav'
import { SOUND_EVENT, readSoundSetting, writeSoundSetting } from '../utils/stanceSound'
import LocationPickerDialog from './LocationPickerDialog'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import { storyHref } from '../utils/storyPath'

const DATA_EXPLORER_ENTRY = `${DATA_EXPLORER_MAP_BASE}/us/2024/median_household_income`
/** Between PHONE_BREAKPOINT and this width the place toggle takes its own row under the brand, links and account (#1566). */
const PLACE_ROW_BREAKPOINT = 1024
/** Below this width the header is one row (brand, State/National, account) and the links live in the account menu. */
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
.site-header .sh-top { display: flex; align-items: center; gap: 16px; max-width: 1280px; margin: 0 auto; padding: 5px 20px; position: relative; z-index: 3; background: #fff; }
.site-header .sh-brand { display: flex; align-items: center; gap: 10px; flex-shrink: 0; text-decoration: none; color: ${INK}; }
.site-header .sh-nav { display: flex; align-items: center; gap: 20px; flex: none; margin-left: auto; }
.site-header .sh-navlink { position: relative; background: none; border: none; padding: 6px 0; font-size: 15px; font-weight: 600; color: #3f3f3a; cursor: pointer; font-family: inherit; text-decoration: none; white-space: nowrap; }
.site-header .sh-navlink::after { content: ''; position: absolute; left: 0; right: 0; bottom: -4px; height: 3px; width: 0; margin: 0 auto; background: ${TEAL}; transition: width .2s ease; }
.site-header .sh-navlink:hover { color: ${TEAL_DARK}; }
.site-header .sh-navlink.active { color: ${TEAL_DARK}; }
.site-header .sh-navlink.active::after { width: 100%; }
/* #2603: the Search icon is underlined like the section links while the search section is in view (or on /search). */
.site-header .sh-search-control { position: relative; }
.site-header .sh-search-control::after { content: ''; position: absolute; left: 6px; right: 6px; bottom: -4px; height: 3px; width: 0; margin: 0 auto; background: ${TEAL}; transition: width .2s ease; }
.site-header .sh-search-control[aria-current="page"]::after { width: calc(100% - 12px); }
.site-header .sh-search-controls { display: flex; align-items: center; gap: 4px; flex: none; }
.site-header .sh-search-control { display: grid; place-items: center; width: 40px; height: 40px; border: 0; border-radius: 8px; background: transparent; color: #57534e; cursor: pointer; }
.site-header .sh-search-control:hover { background: ${TEAL_TINT}; color: ${TEAL_DARK}; }
.site-header .sh-actions { display: flex; align-items: center; gap: 8px; flex: none; }
.site-header .sh-btn { display: inline-flex; align-items: center; justify-content: center; min-height: 40px; padding: 0 16px; border-radius: 10px; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; white-space: nowrap; text-decoration: none; }
.site-header .sh-btn-solid { border: none; background: ${TEAL_DARK}; color: #fff; }
.site-header .sh-btn-solid:hover { background: #115e59; }
.site-header .sh-account-login { gap: 6px; min-height: 36px; padding: 0 14px; background: ${INK}; }
.site-header .sh-account-login:hover { background: #292524; }
.site-header .sh-account-icon { display: none; }
.site-header .sh-profile { display: flex; align-items: center; gap: 8px; min-height: 40px; padding: 2px 0 2px 6px; border: 0; border-radius: 8px; background: transparent; color: #44403c; font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; }
.site-header .sh-profile:hover { background: ${TEAL_TINT}; }
.site-header .sh-profile-name { max-width: 10em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.site-header .sh-profile-avatar { display: grid; place-items: center; flex: none; width: 34px; height: 34px; border: 2px solid ${TEAL}; border-radius: 50%; object-fit: cover; background: ${TEAL_DARK}; color: #fff; font-weight: 700; }
.site-header .sh-trend { display: flex; align-items: center; gap: 10px; max-width: 1280px; margin: 0 auto; padding: 8px 20px 10px; border-top: 1px solid ${HEADER_LINE}; overflow: hidden; }
.site-header .sh-trend-icon { flex: none; color: ${TEAL_DARK}; font-size: 14px; line-height: 1; }
.site-header .sh-trend-scroll { flex: 1; overflow-x: auto; overscroll-behavior-x: contain; scrollbar-width: none; min-width: 0; padding-bottom: 2px; scroll-snap-type: x proximity; }
.site-header .sh-trend-scroll::-webkit-scrollbar { display: none; }
.site-header .sh-trend-track { display: flex; align-items: center; gap: 8px; width: max-content; }
.site-header .sh-trend-arrows { display: flex; align-items: center; gap: 2px; flex: none; }
.site-header .sh-trend-arrow { display: grid; place-items: center; width: 32px; height: 32px; padding: 0; border: 0; border-radius: 6px; background: transparent; color: ${TEAL_DARK}; cursor: pointer; }
.site-header .sh-trend-arrow:hover { background: ${TEAL_TINT}; }
.site-header .sh-trend-arrow:disabled { visibility: hidden; }
.site-header .sh-pill[data-clipped] { visibility: hidden; }
.site-header .sh-pill { scroll-snap-align: start; display: inline-flex; align-items: center; gap: 6px; flex: none; height: 32px; padding: 0 12px; border-radius: 999px; border: none; background: ${TEAL_TINT}; color: ${TEAL_DARK}; font: inherit; font-size: 13px; font-weight: 600; text-decoration: none; white-space: nowrap; cursor: pointer; }
.site-header .sh-pill:hover { background: rgba(13,148,136,0.16); color: ${TEAL_DARK}; }
.site-header .sh-pill[aria-current="true"] { background: ${TEAL_DARK}; color: #fff; font-weight: 700; }
.site-header .sh-pill-plus { font-size: 14px; font-weight: 500; color: ${TEAL_DARK}; }
.site-header button:focus-visible, .site-header a:focus-visible { outline: 2px solid ${TEAL_DARK}; outline-offset: 2px; }
.site-header .sh-ptoggle { display: inline-flex; align-items: stretch; max-width: 100%; border: 1px solid ${TEAL_BORDER}; border-radius: 999px; overflow: hidden; background: #fff; }
.site-header .sh-ptoggle-btn { display: inline-flex; align-items: center; gap: 4px; min-height: 36px; min-width: 0; padding: 0 10px; border: none; background: none; color: ${TEAL_DARK}; font: inherit; font-size: 13px; font-weight: 700; cursor: pointer; white-space: nowrap; transition: background-color 180ms linear, color 180ms linear; }
.site-header .sh-ptoggle-btn + .sh-ptoggle-btn { border-left: 1px solid ${TEAL_BORDER}; }
.site-header .sh-ptoggle-btn[aria-pressed="true"] { background: ${TEAL_DARK}; color: #fff; }
.site-header .sh-place-slot { display: flex; min-width: 0; max-width: 240px; flex: none; }
.site-header .sh-ptoggle-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; max-width: 12em; }
.site-header .sh-ptoggle-caret { font-size: 11px; }
.site-header .sh-ptoggle-btn:focus-visible { outline: 2px solid ${TEAL_DARK}; outline-offset: -4px; }
@media (prefers-reduced-motion: reduce) { .site-header .sh-ptoggle-btn { transition: none; } }
.site-header .sh-ptoggle-btn[aria-pressed="true"]:focus-visible { outline-color: #fff; }
.site-header .sh-ptoggle-btn:not([aria-pressed="true"]):hover { background: ${TEAL_TINT}; }
@media (max-width: 379px) { .site-header .sh-ptoggle-text { max-width: 6.5em; } .site-header .sh-ptoggle-btn { padding: 0 8px; } }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes sh-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes sh-drop { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: none; } }
@media (max-width: ${PLACE_ROW_BREAKPOINT - 1}px) {
  .site-header .sh-top { flex-wrap: wrap; row-gap: 6px; padding-left: 12px; padding-right: 12px; gap: 10px; }
  .site-header .sh-trend { padding-left: 12px; padding-right: 12px; }
  .site-header .sh-nav { gap: 14px; }
  .site-header .sh-place-slot { order: 10; flex: 1 0 100%; max-width: none; padding-bottom: 2px; }
}
/* A story on a phone (#1764): while the story's own bar is in the page (ScopeBar marks itself data-story-bar when it
   carries the place and topic controls), the row of topic chips is not drawn. The two bars took 158px before a screen of
   the story started. The rule follows the bar, not the address: a story's address with no story (still loading, failed,
   or mistyped) has no bar, and keeps the chips. 767px is where the story's phone layout starts. */
@media (max-width: 767px) {
  body:has([data-story-bar]) .site-header .sh-trend { display: none; }
}
@media (max-width: 760px) {
  .site-header .sh-account-login { padding: 0 10px; font-size: 13px; }
  .site-header .sh-profile-name { display: none; }
}
/* Phones (#1566): one row of brand · State/National · account. The links and search move into the account menu. */
.site-header .sh-dd-nav, .site-header .sh-dd-sep { display: none; }
@media (max-width: ${PHONE_BREAKPOINT - 1}px) {
  .site-header .sh-top { flex-wrap: nowrap; gap: 8px; }
  .site-header .sh-brand-text { display: none; }
  .site-header .sh-place-slot { order: 0; flex: 1 1 auto; min-width: 0; padding-bottom: 0; }
  .site-header .sh-nav, .site-header .sh-search-controls { display: none; }
  .site-header .sh-actions { margin-left: auto; }
  .site-header .sh-account-label, .site-header .sh-account-caret { display: none; }
  .site-header .sh-account-icon { display: block; }
  .site-header .sh-account-login { width: 40px; padding: 0; }
  .site-header .sh-dd-nav { display: block; }
  .site-header .sh-dd-sep { display: block; height: 1px; margin: 4px 6px; background: #f5f5f4; }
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
  const { location: savedLocation } = useLocationContext()
  const pickPlace = usePlacePick()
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
  // Which in-page section is currently active, so its nav link stays highlighted
  // after a click and as the user scrolls through it.
  const [activeSection, setActiveSection] = useState('')
  const { user, isAuthenticated, login, logout, isLoading: authLoading } = useAuth()
  // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=, so the header names the story's place.
  const searchParams = useMemo(() => queryFormLocation(location.pathname, location.search).search, [location.pathname, location.search])
  // The place the header names (#1191): the URL's ?state=&city=, else the saved location. Never a hard-coded place.
  // On a scope-aware page it names the page's actual scope (#1205): the URL's place, or National (offering the saved town
  // in one click). On home and other pages it names the reader's town.
  const placeState = headerPlaceState(location.pathname, searchParams, savedLocation)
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
  const currentTopic = homeTopics ? askedStory(searchParams) || DEFAULT_STORY : storyRoute?.params.storyId
  const rowPills = useMemo(() => headerRowPills(trendPills, DEFAULT_STORY, currentTopic), [trendPills, currentTopic])
  const trendScroll = useRef<HTMLDivElement>(null)
  const trendTrack = useRef<HTMLDivElement>(null)
  const [trendEdges, setTrendEdges] = useState({ back: false, next: false })
  const reducedMotion = usePrefersReducedMotion()
  const hasTrendPills = rowPills.length > 0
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
  }, [rowPills, currentTopic])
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
  const closePicker = useCallback(() => setPickerOpen(false), [])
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

  // Scroll-spy: highlight the nav link for whichever section sits in the middle
  // of the viewport. Only the home page hosts these sections, so clear the
  // active section on every other route.
  useEffect(() => {
    if (location.pathname !== '/') {
      setActiveSection('')
      return
    }
    const ids = ['data-stories', 'search', 'places', 'how-it-works', 'impact']
    // The section crossing the middle of the screen is active; between sections (the meetings and maps in the
    // middle of the page) none is, so no tab stays lit over unrelated content.
    const inView = new Set<string>()
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) inView.add(e.target.id)
          else inView.delete(e.target.id)
        })
        setActiveSection(ids.find((id) => inView.has(id)) ?? '')
      },
      { rootMargin: '-50% 0px -50% 0px' },
    )
    // Sections may mount a frame after the header; defer the lookup so we attach.
    const raf = requestAnimationFrame(() => {
      ids.forEach((id) => {
        const el = document.getElementById(id)
        if (el) observer.observe(el)
      })
    })
    return () => {
      cancelAnimationFrame(raf)
      observer.disconnect()
    }
  }, [location.pathname])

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

  // Data Stories, Search and How It Works are sections of the home page (#975): on home we smooth-scroll to it;
  // elsewhere we route home with a hash so HomeV9's hash-scroll effect lands on the right section.
  const goSection = (id: string) => {
    setActiveSection(id) // keep the clicked link highlighted immediately
    const query = carriedQuery()
    if (location.pathname === '/') {
      // Already home: keep or set the carried place (compared by value, not by encoding), then scroll. The home page
      // doesn't remount on a same-route navigate, so the scroll can't wait for its hash effect.
      const here = new URLSearchParams(location.search)
      const q = new URLSearchParams(query)
      const herePlace = carriedPlace('/', here)
      const samePlace = (herePlace?.state ?? '') === (q.get('state') ?? '') && (herePlace?.city ?? '') === (q.get('city') ?? '')
      if (!samePlace) navigate(`/${query}#${id}`, { replace: true })
      requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' }))
    } else {
      navigate(`/${query}#${id}`)
    }
  }

  // Impact moved to the footer's Site links (#1191). Chat & Contact lives in the account menu and the footer (#952).
  const active = activeNavKey(location.pathname, activeSection)
  const goHome = () => {
    setShowLoginMenu(false)
    setActiveSection('')
    // Home keeps the chosen place (#1341): the mark from a story or Places goes to /?state=&city= (or ?scope=national).
    const onCleanHome = location.pathname === '/' && !location.hash && !location.search
    if (location.pathname !== '/') {
      const next = carriedQuery()
      const national = searchParams.get('scope') === 'national'
      navigate(`/${next || (national ? '?scope=national' : '')}`)
    } else if (!onCleanHome && location.hash) {
      navigate({ pathname: '/', search: location.search })
    }
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
    window.dispatchEvent(new CustomEvent('open-navigator:go-home'))
  }
  const carried = carriedQuery()
  const homeHref = `/${carried || (searchParams.get('scope') === 'national' ? '?scope=national' : '')}`
  const searchHref = (term: string) => {
    const params = new URLSearchParams(carried)
    if (term) params.set('q', term)
    const query = params.toString()
    return query ? `/search?${query}` : '/search'
  }
  const filtersLink = searchFiltersTarget(location.pathname, location.search, location.state, carried)
  const navItems: { key: NavKey; label: string; href: string; onClick: () => void }[] = [
    { key: 'stories', label: 'Data stories', href: `/stories${carried}`, onClick: () => goSection('data-stories') },
    { key: 'places', label: 'Your town', href: `/${carried}#places`, onClick: () => goSection('places') },
    { key: 'how', label: 'How it works', href: `/${carried}#how-it-works`, onClick: () => goSection('how-it-works') },
  ]
  /** A plain left click runs `run` in place; a modified or middle click opens the link's href as the browser would. */
  const onNavClick = (run: () => void) => (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    run()
  }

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
        Data explorer
      </button>
    </>
  )

  /** The weekly newsletter's past issues and the email and alert switches (#4130, owner), signed in or out. */
  const stayInformedSection = (style: CSSProperties, done: () => void) => (
    <>
      <div style={menuSectionLabel}>Stay informed</div>
      <button type="button" style={style} onClick={() => { done(); navigate(newsletterArchiveHref(placeState)) }}>Past newsletters</button>
      <button type="button" style={style} onClick={() => { done(); navigate(SUBSCRIPTIONS_PATH) }}>Newsletter and alerts</button>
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
  /** On phones the account menu leads with the site links and search (#1566); hidden from 640px up by CSS. */
  const phoneNav = (
    <>
      {navItems.map(({ key, label, href, onClick }) => (
        <a
          key={key}
          href={href === '/?' ? '/' : href}
          className="sh-dd-nav"
          aria-current={active === key ? 'page' : undefined}
          style={{ ...menuBtn, display: undefined, fontWeight: 600, color: active === key ? TEAL_DARK : menuBtn.color }}
          onClick={onNavClick(() => {
            setShowLoginMenu(false)
            onClick()
          })}
        >
          {label}
        </a>
      ))}
      <a
        href={`/${carried}#search`}
        className="sh-dd-nav"
        aria-current={active === 'search' ? 'page' : undefined}
        style={{ ...menuBtn, display: undefined, fontWeight: 600, color: active === 'search' ? TEAL_DARK : menuBtn.color }}
        onClick={onNavClick(() => {
          setShowLoginMenu(false)
          goSection('search')
        })}
      >
        Search
      </a>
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
    <header ref={headerRef} className="site-header" style={{ position: 'sticky', top: 0, zIndex: 50 }}>
      <style>{HEADER_CSS}</style>
      <div className="sh-top">
        <Link to={homeHref} onClick={onNavClick(goHome)} aria-label="CommunityOne Navigator home" data-testid="header-home-link" className="sh-brand">
          {/* #3287: circular C1 badge is part of the full brand mark on desktop and mobile alike. */}
          <div
            className="font-mono-x"
            aria-hidden="true"
            style={{ width: 34, height: 34, borderRadius: '50%', border: `2px solid ${TEAL}`, display: 'grid', placeItems: 'center', fontWeight: 800, color: TEAL_DARK, fontSize: 13 }}
          >
            C1
          </div>
          <div className="sh-brand-text">
            {/* Owner, #4244: one name on two lines, "CommunityOne Navigator". Never "Open Navigator". */}
            <div className="font-display" style={{ fontSize: 18, fontWeight: 700, lineHeight: 1.05, letterSpacing: '-0.02em' }}>
              CommunityOne
            </div>
            <div className="sh-brand-sub" style={{ fontSize: 12, fontWeight: 600, color: '#57534e', letterSpacing: '0.02em' }}>
              Navigator
            </div>
          </div>
        </Link>

        <div className="sh-place-slot">
          <HeaderPlaceScope onPickPlace={openPicker} />
        </div>

        <nav className="sh-nav" aria-label="Main">
          {navItems.map(({ key, label, href, onClick }) => (
            <a
              key={key}
              href={href === '/?' ? '/' : href}
              className={'sh-navlink' + (active === key ? ' active' : '')}
              aria-current={active === key ? 'page' : undefined}
              onClick={onNavClick(onClick)}
            >
              {label}
            </a>
          ))}
        </nav>

        <div className="sh-search-controls">
          <Link
            to={{ pathname: '/', search: homeTopics ? location.search : carried, hash: '#search' }}
            className="sh-search-control"
            aria-label="Search meetings and stories"
            aria-current={active === 'search' ? 'page' : undefined}
            style={active === 'search' ? { color: TEAL_DARK, background: '#f0fdfa' } : undefined}
            onClick={onNavClick(() => {
              setShowLoginMenu(false)
              goSection('search')
            })}
          >
            <Search size={18} strokeWidth={1.75} aria-hidden="true" />
          </Link>
          <Link
            to={filtersLink.to}
            replace={filtersLink.replace}
            state={filtersLink.state}
            onClick={onNavClick(() => {
              setShowLoginMenu(false)
              const liveState = (window.history.state as { usr?: unknown } | null)?.usr
              const target = searchFiltersTarget(
                location.pathname,
                location.search,
                location.state,
                carried,
                window.location.pathname,
                window.location.search,
                liveState,
              )
              navigate(target.to, { replace: target.replace, state: target.state })
            })}
            className="sh-search-control sh-search-filters"
            aria-label="Open search filters"
            aria-haspopup="dialog"
          >
            <SlidersHorizontal size={18} strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>

        <div className="sh-actions">
          {authLoading ? (
            <div style={{ width: 34, height: 34, borderRadius: '50%', border: `3px solid #e7e5e4`, borderTopColor: TEAL, animation: 'spin 0.8s linear infinite' }} />
          ) : isAuthenticated && user ? (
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
                  <span className="sh-profile-avatar" aria-hidden="true">{userName.charAt(0).toUpperCase()}</span>
                )}
              </button>
              {showLoginMenu && (
                <div style={{ position: 'absolute', right: 0, top: '100%', marginTop: 8, width: 220, background: '#fff', border: '1px solid #e7e5e4', borderRadius: 12, boxShadow: '0 16px 32px rgba(28,25,23,0.12)', padding: 6, zIndex: 60 }}>
                  {phoneNav}
                  {soundItem}
                  {accountLinks(menuBtn, () => setShowLoginMenu(false))}
                </div>
              )}
            </div>
          ) : (
            <div style={{ position: 'relative' }}>
              <button
                type="button"
                className="sh-btn sh-btn-solid sh-account-login"
                aria-label="Register/Login"
                aria-expanded={showLoginMenu}
                onClick={() => setShowLoginMenu(!showLoginMenu)}
              >
                <span className="sh-account-label">Register/Login</span>
                <ChevronDown size={14} className="sh-account-caret" aria-hidden="true" />
                <UserRound size={18} className="sh-account-icon" aria-hidden="true" />
              </button>
              {showLoginMenu && (
                <div style={{ position: 'absolute', right: 0, top: '100%', marginTop: 8, width: 220, background: '#fff', border: '1px solid #e7e5e4', borderRadius: 12, boxShadow: '0 16px 32px rgba(28,25,23,0.12)', padding: 8, zIndex: 60 }}>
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
          <span className="sh-trend-icon" aria-hidden="true" title="Trending">↗</span>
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
                    onClick={homeTopics ? () => scrollToTopForTopic(window, reducedMotion) : undefined}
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
        current={placeLabel}
        onPicked={pickPlace}
        thisWeekHref={thisWeekHref(placeState)}
        currentPlace={placeState.kind === 'scoped' || placeState.kind === 'town' ? placeState.place : placeState.kind === 'national-saved' ? placeState.saved : null}
      />
    </header>
  )
}

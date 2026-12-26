import AllResults from '../components/search/AllResults'
import SearchQuestions from '../components/search/SearchQuestions'
import { LIVE_SEARCH_WAIT_MS, liveQuery } from '../utils/liveSearch'
import { asksForSearch, jumpToSection, SEARCH_HASH, SEARCH_OWN_STATE, SEARCH_SECTION_ID, searchScopeLabel, TOWN_LEFT_OUT, type SearchPlace } from '../utils/searchSection'
import { useState, useRef, useEffect, useMemo, useCallback } from 'react'
import DateFilter from '../components/search/DateFilter'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import FilterChips from '../components/search/FilterChips'
import NothingFound from '../components/search/NothingFound'
import SearchBrowse from '../components/search/SearchBrowse'
import SearchResultTabsMobile from '../components/search/SearchResultTabsMobile'
import SearchStart from '../components/search/SearchStart'
import TickBox from '../components/search/TickBox'
import { PlacesHandoff } from '../components/search/PlacesHandoff'
import { SpellingCorrection } from '../components/search/SpellingCorrection'
import { placesHandoffMode } from '../lib/placesBrowseUrl'
import { Link, useNavigate, useSearchParams, useLocation } from 'react-router-dom'
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import api from '../lib/api'
import { fetchTabCounts, PREVIEW_TYPES } from '../lib/searchTabCounts'
import { buildResultTabs, defaultTab, formatTabCount, hasUncountedType, resultListState, sortOptionsForTab, tabNoun, totalLabel, unservedTabMessage } from '../lib/searchTabState'
import { fetchTopics, type TopicSummary } from '../api/topics'
import { fetchMeetingBodies } from '../api/meetings'
import { BodyFilterView } from '../components/BodyFilter'
import { CountyBroadenView, broadenTarget, fetchCountyOf } from '../components/CountyBroaden'
import StateSelect from '../components/StateSelect'
import { withStateFilter } from '../lib/searchStateFilter'
import { internalMeetingUrl } from '../lib/meetingHref'
import { STATE_CODES } from '../lib/usStates'
import { grouped } from '../utils/resultGroups'
import { DATED_TYPES, datesFromUrl, rangeLabel } from '../utils/searchDates'
import { pageFromUrl, patchSearch, typesFromUrl, typesParam, type FilterChip, type SearchPatch } from '../utils/searchUrl'
import { sanitizeBody, meetingsScopeLabel } from '../lib/bodyFilter'
import { fetchPolicyQuestions, type PolicyQuestionSummary } from '../api/policyQuestions'
import { withSpan } from '../instrumentation'
import {
  ArrowLeftIcon,
  MagnifyingGlassIcon,
  UserIcon, 
  CalendarIcon,
  BuildingOfficeIcon,
  HeartIcon,
  XMarkIcon,
  AdjustmentsHorizontalIcon,
  CheckIcon,
  MapPinIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  GlobeAltIcon,
  VideoCameraIcon,
  DocumentTextIcon,
  ChatBubbleBottomCenterTextIcon,
  ScaleIcon,
  BanknotesIcon,
  MegaphoneIcon,
  NewspaperIcon,
  EnvelopeIcon,
  DocumentMagnifyingGlassIcon,
  QuestionMarkCircleIcon
} from '@heroicons/react/24/outline'
import { formatCurrency, formatCityState, titleCaseCity, expandStateName } from '../utils/formatters'
import MeetingThumbnail from '../components/MeetingThumbnail'
import { inferThumbnailKind } from '../lib/youtubeThumbnail'
import { newsToCardFields } from '../lib/newsSearch'
import { StoryCard, CONTESTED_LENS, DECISION_LENS, TRANSCRIPT_LENS, NEWS_LENS, type RenderCard } from '../components/StoryLenses'
import { collapseDoublePeriods } from '../lib/highlight'
import { isDisputedMetadata } from '../utils/disputed'
import { parseSpeaker } from '../lib/speakers'
import { DocumentViewerProvider, useDocumentViewer } from '../components/DocumentViewerContext'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { ORG_SUBTYPES, orgTypesLabel, parseOrgTypes, type OrgSubtype } from '../lib/searchCategories'
import {
  fetchLegislation,
  fetchLegislationFacets,
  legislationScopeLabel,
  type LegislationItem,
  type LegislationFacets,
  type LegislationResponse,
} from '../api/legislation'

type SearchResultType =
  | 'leader'
  | 'person'
  | 'meeting'
  | 'organization'
  | 'cause'
  | 'bill'
  | 'topic'
  | 'decision'
  | 'document'
  | 'meeting_document'
  | 'grant'
  | 'grant_opportunity'
  | 'news'
  | 'newsletter'
  | 'question'

interface SearchResult {
  type: SearchResultType
  result_type?: SearchResultType
  title: string
  subtitle: string
  description: string
  // Optional: a result with no stable detail key (e.g. an MDM person with a
  // null person_uid) comes back with no url and renders as non-clickable.
  url?: string | null
  score: number
  // Loosely typed grab-bag, but a few keys are contractually meaningful:
  //  - analysis_pending (meeting results): true ⇒ an UNANALYZED meeting shown
  //    because its raw transcript is available. Such results have NO
  //    event_meeting_id, carry an EXTERNAL YouTube `url`, and put a transcript
  //    snippet (possibly with <mark>…</mark> highlights) in `description`.
  //    false/absent ⇒ an AI-analyzed meeting that deep-links to /meetings/{id}.
  //  - video_id (meeting results): YouTube video id for unanalyzed meetings.
  metadata: Record<string, any> & {
    analysis_pending?: boolean
    video_id?: string
    event_meeting_id?: number | string
    meeting_id?: number | string
    // Raw AI speaker slugs for a decision result; parsed client-side into the
    // card's "Voices" attribution row. Absent when the result has no testimony.
    speakers?: string[]
  }
}

interface SearchResponse {
  query: string
  // #4141: the spelling searched when the typed query matched nothing (null when searched as typed).
  corrected_query?: string | null
  corrected_from?: string | null
  total_results: number
  type_totals?: {
    leaders?: number
    persons?: number
    meetings: number
    organizations: number
    causes: number
    bills: number
    topics: number
    decisions: number
    jurisdictions: number
    documents?: number
    meeting_documents?: number
    grants?: number
    grant_opportunities?: number
    news?: number
    newsletters?: number
    questions?: number
  }
  /** Real per-sub-type organization counts (requested with facets=org_type, #1221). */
  org_type_totals?: Record<string, number>
  /** Types asked for whose list timed out (#4162): their rows are missing, not zero. */
  timed_out_types?: string[]
  /** Requested types not served on this site yet (#4330): missing table or disabled; never zero. */
  unserved_types?: string[]
  /** Optional count of searched meetings when a quoted exact-name search finds 0 mentions (#4366). */
  meetings_searched?: number
  results: {
    leaders?: SearchResult[]
    persons?: SearchResult[]
    meetings: SearchResult[]
    organizations: SearchResult[]
    causes: SearchResult[]
    bills: SearchResult[]
    topics: SearchResult[]
    decisions: SearchResult[]
    jurisdictions?: SearchResult[]
    documents?: SearchResult[]
    meeting_documents?: SearchResult[]
    grants?: SearchResult[]
    grant_opportunities?: SearchResult[]
    news?: SearchResult[]
    newsletters?: SearchResult[]
    questions?: SearchResult[]
  }
  pagination: {
    page: number
    limit: number
    offset: number
    total_pages: number
    has_next: boolean
    has_prev: boolean
  }
  filters: {
    state?: string
    city?: string
    ntee_code?: string
    org_type?: string[]
    types: string[]
    // True when the backend parsed a "<city> <state>" query (e.g.
    // "atlanta georgia") into the state/city scope rather than them being
    // passed explicitly — the UI mirrors that scope into its filters + URL.
    auto_detected_place?: boolean
  }
}

// The result-type vocabulary, shared by the URL whitelist and the Advanced
// Filters "Result types" checkbox group. Previously the pills were a separate
// inline array in the filter bar; that confusing pill row was removed in favor
// of a single source of truth surfaced inside the flyout.
const RESULT_TYPES = [
  { type: 'leaders', label: 'Officials' },
  // 'persons' (non-government people from mdm_person) is intentionally omitted:
  // the backend gates that category off (PERSONS_SEARCH_ENABLED) to stay within
  // Neon free-tier storage. Government leaders remain searchable via 'leaders'.
  // Re-add this entry if the backend flag is flipped back on.
  { type: 'organizations', label: 'Organizations' },
  { type: 'causes', label: 'Causes' },
  { type: 'meetings', label: 'Meetings' },
  // 'documents' = meeting transcripts (full-text searched). Most fluoride/
  // policy-term hits live in the transcript body, not in meeting titles or
  // extracted decisions, so this is often the only category that surfaces them.
  // Labelled for what a row is, a passage of a transcript (#4567).
  { type: 'documents', label: 'Transcript passages' },
  // 'meeting_documents' = official meeting PDFs (agenda / minutes / attachments)
  // from public.event_meeting_document, full-text searched over extracted PDF
  // content where present. Distinct from 'documents' (transcripts) above.
  { type: 'meeting_documents', label: 'Agendas and minutes' },
  { type: 'bills', label: 'Bills' },
  { type: 'topics', label: 'Topics' },
  { type: 'decisions', label: 'Decisions' },
  { type: 'grants', label: 'Grants' },
  { type: 'grant_opportunities', label: 'Grant opportunities' },
  { type: 'news', label: 'News' },
  // Past Our Town Weekly editions, found by their words (#4415).
  { type: 'newsletters', label: 'Newsletters' },
  // Cross-jurisdiction policy questions (the "big questions" registry).
  { type: 'questions', label: 'Questions' },
  // Cities, counties, states, school districts (public.jurisdictions) — the API
  // has always returned these; the checkbox was missing so the tab was unreachable (#1221).
  { type: 'jurisdictions', label: 'Places' },
] as const

const ALL_RESULT_TYPE_KEYS = RESULT_TYPES.map((t) => t.type) as readonly string[]

const NO_ROWS: SearchResponse = {
  query: '',
  total_results: 0,
  results: { meetings: [], organizations: [], causes: [], bills: [], topics: [], decisions: [] },
  filters: { types: [] },
  pagination: { page: 1, limit: 20, offset: 0, total_pages: 0, has_next: false, has_prev: false },
}

// Tab order for the results view. Each result type that returns hits becomes a
// tab; only the active tab's section renders. Decisions lead because the Money
// Moves / civic-decision lenses are the primary reason users reach search; the
// remaining tabs follow the long-standing section order. `key` matches the
// keys of SearchResponse.results / type_totals so counts resolve directly.
const RESULT_TABS = [
  { key: 'decisions', label: 'Decisions' },
  { key: 'leaders', label: 'Officials' },
  { key: 'persons', label: 'People' },
  { key: 'organizations', label: 'Organizations' },
  { key: 'causes', label: 'Causes' },
  { key: 'meetings', label: 'Meetings' },
  { key: 'documents', label: 'Transcript passages' },
  { key: 'meeting_documents', label: 'Agendas and minutes' },
  { key: 'bills', label: 'Bills' },
  { key: 'legislation', label: 'Local laws' },
  { key: 'topics', label: 'Topics' },
  { key: 'questions', label: 'Questions' },
  { key: 'grants', label: 'Grants' },
  { key: 'grant_opportunities', label: 'Grant opportunities' },
  { key: 'news', label: 'News' },
  { key: 'newsletters', label: 'Newsletters' },
  { key: 'jurisdictions', label: 'Places' },
] as const

// Advanced "Cause" filter options — the EveryOrg cause taxonomy. The `id` is the
// cause slug the API's CAUSE_KEYWORDS map / ?cause_id= expects; KEEP IN SYNC with
// api/routes/search.py CAUSE_KEYWORDS. A cause narrows decisions/meetings/topics
// to its keyword set, matched through child decisions then transcript content.
const CAUSE_OPTIONS: { id: string; label: string }[] = [
  { id: 'animals', label: 'Animals' },
  { id: 'arts', label: 'Arts & Culture' },
  { id: 'climate', label: 'Climate' },
  { id: 'disasters', label: 'Disaster Relief' },
  { id: 'education', label: 'Education' },
  { id: 'environment', label: 'Environment' },
  { id: 'foodbanks', label: 'Food & Hunger' },
  { id: 'health', label: 'Health' },
  { id: 'humanitarian', label: 'Humanitarian' },
  { id: 'justice', label: 'Justice & Equity' },
  { id: 'lgbt', label: 'LGBTQ' },
  { id: 'mental-health', label: 'Mental Health' },
  { id: 'religion', label: 'Religion' },
  { id: 'seniors', label: 'Seniors' },
  { id: 'water', label: 'Water' },
  { id: 'women', label: 'Women' },
  { id: 'youth', label: 'Youth' },
]

// The IRS's groups of nonprofits (NTEE), for the Organizations filter and its chip.
const NTEE_LABELS: Record<string, string> = {
  A: 'Arts & Culture',
  B: 'Education',
  C: 'Environment',
  D: 'Animal-Related',
  E: 'Health',
  F: 'Mental Health',
  G: 'Diseases',
  H: 'Medical Research',
  I: 'Crime & Legal',
  J: 'Employment',
  K: 'Food & Agriculture',
  L: 'Housing',
  M: 'Public Safety',
  N: 'Recreation & Sports',
  O: 'Youth Development',
  P: 'Human Services',
  Q: 'International',
  R: 'Civil Rights',
  S: 'Community',
  T: 'Philanthropy',
  U: 'Science',
  V: 'Social Science',
  W: 'Public Affairs',
  X: 'Religion',
  Y: 'Mutual Benefit',
}

const DOC_TYPE_LABELS: Record<string, string> = { agenda: 'Agendas', minutes: 'Minutes', attachment: 'Attachments' }

const SORT_LABELS: Record<string, string> = {
  date_desc: 'Newest first',
  date_asc: 'Oldest first',
  theme: 'Theme, A to Z',
  outcome: 'Outcome, A to Z',
  'name-asc': 'Name, A to Z',
  'name-desc': 'Name, Z to A',
  'revenue-desc': 'Most revenue first',
  'revenue-asc': 'Least revenue first',
  'assets-desc': 'Most assets first',
  'assets-asc': 'Least assets first',
}

// Stable dot color for a cause/NTEE string (small palette, hashed by key).
const CAUSE_DOT_PALETTE = [
  '#2F5D62', // teal
  '#3B82F6', // blue
  '#8B5CF6', // violet
  '#EC4899', // pink
  '#F59E0B', // amber
  '#10B981', // emerald
  '#EF4444', // red
  '#6366F1', // indigo
]

function causeDotColor(key: string): string {
  let hash = 0
  for (let i = 0; i < key.length; i++) {
    hash = (hash * 31 + key.charCodeAt(i)) | 0
  }
  return CAUSE_DOT_PALETTE[Math.abs(hash) % CAUSE_DOT_PALETTE.length]
}

// Format a 9-digit IRS EIN as "XX-XXXXXXX"; leave anything else untouched.
function formatEin(ein: string): string {
  const digits = ein.replace(/\D/g, '')
  return digits.length === 9 ? `${digits.slice(0, 2)}-${digits.slice(2)}` : ein
}

// Searchable Topic picker — replaces a long native <select> over the civic-topic
// catalog with a type-to-filter combobox. Closed: shows the selected topic name.
// Open: a search box that narrows the list as you type. Selecting (or clearing)
// calls back with the topic id string the URL/query binds to ('' = All Topics).
function TopicTypeahead({
  topics,
  selectedId,
  onSelect,
}: {
  topics: TopicSummary[]
  selectedId: string
  onSelect: (id: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const containerRef = useRef<HTMLDivElement>(null)

  const selected = topics.find((t) => String(t.topic_id) === selectedId) ?? null

  // Close + reset the typed query when clicking outside the combobox.
  useEffect(() => {
    if (!open) return
    const onClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
        setQuery('')
      }
    }
    document.addEventListener('mousedown', onClickOutside)
    return () => document.removeEventListener('mousedown', onClickOutside)
  }, [open])

  const q = query.trim().toLowerCase()
  const matches = q
    ? topics.filter(
        (t) =>
          t.name.toLowerCase().includes(q) ||
          (t.keywords ?? []).some((k) => k.toLowerCase().includes(q)),
      )
    : topics

  const choose = (id: string) => {
    onSelect(id)
    setOpen(false)
    setQuery('')
  }

  return (
    <div className="relative" ref={containerRef}>
      {open ? (
        <div className="relative">
          <MagnifyingGlassIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
          <input
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search topics…"
            className="w-full rounded-lg border border-gray-300 bg-white py-2 pl-9 pr-3 text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="flex w-full items-center justify-between rounded-lg border border-gray-300 bg-white px-3 py-2 text-left text-gray-900 hover:border-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <span className={selected ? 'text-gray-900' : 'text-gray-500'}>
            {selected ? selected.name : 'All Topics'}
          </span>
          {selectedId ? (
            <XMarkIcon
              className="h-4 w-4 text-gray-500 hover:text-gray-600"
              onClick={(e) => {
                e.stopPropagation()
                choose('')
              }}
            />
          ) : (
            <ChevronDownIcon className="h-4 w-4 text-gray-500" />
          )}
        </button>
      )}

      {open && (
        <ul className="absolute z-10 mt-1 max-h-64 w-full overflow-y-auto rounded-lg border border-gray-200 bg-white py-1 shadow-lg">
          <li>
            <button
              type="button"
              onClick={() => choose('')}
              className={`flex w-full items-center px-3 py-2 text-left text-sm hover:bg-gray-50 ${
                selectedId === '' ? 'font-semibold text-primary-700' : 'text-gray-700'
              }`}
            >
              All Topics
            </button>
          </li>
          {matches.map((t) => (
            <li key={t.topic_id}>
              <button
                type="button"
                onClick={() => choose(String(t.topic_id))}
                className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-gray-50 ${
                  String(t.topic_id) === selectedId
                    ? 'font-semibold text-primary-700'
                    : 'text-gray-700'
                }`}
              >
                <span className="truncate">{t.name}</span>
                {t.transcript_occurrences > 0 && (
                  <span className="shrink-0 text-xs text-gray-500">
                    {t.transcript_occurrences.toLocaleString()}
                  </span>
                )}
              </button>
            </li>
          ))}
          {matches.length === 0 && (
            <li className="px-3 py-2 text-sm text-gray-500">No topics match “{query}”.</li>
          )}
        </ul>
      )}
    </div>
  )
}

/** True when a search result's metadata shows a split vote, or no vote with at least two differing views raised (#4790). */
// Render a ts_headline snippet (matched passage wrapped in literal
// <mark>…</mark> markers) as highlighted React nodes WITHOUT
// dangerouslySetInnerHTML: split on the markers and wrap the odd segments in
// <mark>, so every text segment is React-escaped and the raw transcript body
// can never inject markup. Shared by the transcript tiles + the list card.
function highlightSnippet(text: string) {
  return collapseDoublePeriods(text).split(/<\/?mark>/).map((seg, i) =>
    i % 2 === 1 ? (
      <mark key={i} className="bg-yellow-200 text-gray-900 rounded px-0.5">
        {seg}
      </mark>
    ) : (
      <span key={i}>{seg}</span>
    ),
  )
}

/** "Bills", "Bills and Meetings", or "4 kinds of result". */
function typesLabel(types: string[]): string {
  if (types.length === 0) return 'nothing (pick a kind of result)'
  if (types.length > 2) return `${types.length} kinds of result`
  return types.map((t) => RESULT_TYPES.find((r) => r.type === t)?.label ?? t).join(' and ')
}

interface JurisdictionDetail {
  type?: string
  name?: string
  state?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- an older link's own fields, shown as they come
  [field: string]: any
}

/** Older place links carry the whole list of governments in the address. */
function parseJurisdictionDetails(raw: string | null): JurisdictionDetail[] {
  if (!raw) return []
  for (const text of [raw, safeDecode(raw)]) {
    try {
      const parsed = JSON.parse(text)
      return Array.isArray(parsed) ? parsed : []
    } catch {
      // Encoded twice, or not a list: try the other reading.
    }
  }
  return []
}

function safeDecode(raw: string): string {
  try {
    return decodeURIComponent(raw)
  } catch {
    return ''
  }
}

function stateFromDetails(details: JurisdictionDetail[]): string {
  for (const d of details) {
    if (d.state) return d.state
    if (d.type?.toLowerCase() === 'state' && d.name) return STATE_CODES.find((code) => expandStateName(code) === d.name) ?? d.name
  }
  return ''
}

/**
 * Set when the search is the last section of another page (home, #5385) instead of `/search`. `place` holds it to one
 * town; `quiet` shows only the box until the address holds a search. `/search` passes nothing and is unchanged.
 */
export interface EmbeddedSearch {
  place?: SearchPlace
  quiet?: boolean
}

function UnifiedSearchInner({ section }: { section?: EmbeddedSearch }) {
  const navigate = useNavigate()
  const [searchParams, setPageSearchParams] = useSearchParams()
  const place = section?.place
  // As a section, every change to the address keeps `#search`, so the page doesn't jump to its top, and is marked as the
  // search's own, so it doesn't jump to the section either (#5277).
  const embedded = Boolean(section)
  const setSearchParams = useCallback<typeof setPageSearchParams>(
    (next, options) => {
      if (!embedded) return setPageSearchParams(next, options)
      const value = typeof next === 'function' ? next(new URLSearchParams(searchParams)) : next
      const text = new URLSearchParams(value as URLSearchParams).toString()
      navigate({ search: text ? `?${text}` : '', hash: SEARCH_HASH }, { ...options, state: SEARCH_OWN_STATE })
    },
    [embedded, setPageSearchParams, searchParams, navigate],
  )
  // A town's section searches only the kinds of result the API can hold to one town.
  const allowedTypes = place ? ALL_RESULT_TYPE_KEYS.filter((t) => !TOWN_LEFT_OUT.includes(t)) : ALL_RESULT_TYPE_KEYS
  const askedTypes = (params: URLSearchParams) => typesFromUrl(params, ALL_RESULT_TYPE_KEYS).filter((t) => allowedTypes.includes(t))
  /** The same search over a wider area, on the Search page. */
  const widen = (stateCode: string) => {
    const text = withStateFilter(new URLSearchParams(window.location.search), stateCode, query).toString()
    navigate(`/search${text ? `?${text}` : ''}`)
  }
  /** Back to the top of the results. */
  const toTop = () =>
    section ? jumpToSection(document.getElementById(SEARCH_SECTION_ID)) : window.scrollTo({ top: 0, behavior: 'smooth' })
  const routerLocation = useLocation()
  // In-app PDF popout (same react-pdf modal used on the Meeting Documents and
  // Decision Detail pages). Available because UnifiedSearch is wrapped in a
  // DocumentViewerProvider; meeting-document tiles open the PDF here instead of
  // a raw new tab.
  const docViewer = useDocumentViewer()

  // Whether the user arrived here from the home page (which has no sidebar/nav
  // to get back). The Home search navigations tag the route with
  // `state.fromHome`; we capture it ONCE on mount because subsequent
  // setSearchParams calls (filters/pagination) drop location.state, which would
  // otherwise make the back button vanish as soon as the user interacts.
  const [cameFromHome] = useState<boolean>(
    () => Boolean((routerLocation.state as { fromHome?: boolean } | null)?.fromHome),
  )

  // Navigate to a result's detail page, but only when it has a url. Results
  // without a stable detail key (url == null) are rendered non-clickable, so
  // this is a no-op for them instead of routing to a 404.
  //
  // Some result types (e.g. opportunities) carry an EXTERNAL url
  // (https://www.grants.gov/...) that has no matching App.tsx route. Those must
  // open in a new tab instead of being handed to react-router (which would 404).
  const isExternalUrl = (url?: string | null): boolean =>
    !!url && /^https?:\/\//i.test(url)

  const openResult = (url?: string | null) => {
    if (!url) return
    // #4948: never send readers off-site to YouTube for a meeting/recording result — route
    // any served YouTube URL to our in-app /meetings/video/:id detail page (embedded player + sources).
    const internal = internalMeetingUrl(url)
    if (internal) {
      navigate(internal)
    } else if (isExternalUrl(url)) {
      window.open(url, '_blank', 'noopener,noreferrer')
    } else {
      navigate(url)
    }
  }

  // The address is the only place a filter lives (#4267): every value below is read from it, and every control changes it
  // through `change`. Only the text being typed is the page's own, until it is searched for.
  //
  // It starts from the address bar, not from this render: two quick taps would otherwise both start from the same
  // address, and the second would undo the first.
  const change = (patch: SearchPatch, options?: { replace?: boolean }) =>
    setSearchParams(patchSearch(new URLSearchParams(window.location.search), patch), options)
  const activeQuery = searchParams.get('q') || ''
  const [query, setQuery] = useState(activeQuery)
  useEffect(() => setQuery(activeQuery), [activeQuery])
  useDocumentTitle(section ? null : activeQuery.trim() ? `Search: ${activeQuery.trim()}` : 'Search')
  const selectedEin = searchParams.get('ein') || ''
  // What the reader ticked. While a date range is set (#4268) only the kinds that have a date are searched.
  const pickedTypes = askedTypes(searchParams)
  const typesNarrowed = pickedTypes.length !== allowedTypes.length
  const dates = datesFromUrl(searchParams)
  const selectedTypes = dates ? pickedTypes.filter((t) => DATED_TYPES.includes(t)) : pickedTypes
  // Meeting-document type filter ('' = all; 'agenda' | 'minutes' | 'attachment').
  // Gated on the 'meeting_documents' result type.
  const selectedDocType = searchParams.get('document_type') || ''
  const currentPage = pageFromUrl(searchParams)
  const openSearchFilters = routerLocation.state?.openSearchFilters === true
  const [showFilters, setShowFilters] = useState(openSearchFilters)
  useEffect(() => {
    if (openSearchFilters) setShowFilters(true)
  }, [openSearchFilters, routerLocation.key])
  // Which results tab is active. Seeded from ?tab= for shareable deep links;
  // the render-time `effectiveTab` falls back to the first available tab
  // (Decisions when present) so a stale/unavailable selection never blanks the
  // results.
  const activeTab = searchParams.get('tab') || ''
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [activeSuggestionIdx, setActiveSuggestionIdx] = useState(-1)
  const sortBy = searchParams.get('sort') || 'relevance'
  const nteeCategory = searchParams.get('ntee') || ''
  // Organization sub-types (#1221), read straight from ?org_type= — the URL is the
  // authority for both the chip/tab label and the API query, so they can't drift.
  // Ignored (no chip, not sent) while the Organizations type itself is unticked,
  // so the label never names a filter that applies to nothing on screen.
  const orgTypesInUrl = parseOrgTypes(searchParams.get('org_type'))
  const orgTypes = selectedTypes.includes('organizations') ? orgTypesInUrl : []
  const orgTypesKey = orgTypes.join(',')
  const setOrgTypes = (next: string[]) => change({ org_type: next.join(',') })
  const toggleOrgType = (id: OrgSubtype) => {
    const now = parseOrgTypes(new URLSearchParams(window.location.search).get('org_type'))
    setOrgTypes(now.includes(id) ? now.filter((o) => o !== id) : [...now, id])
  }

  // Legislation-tab filters: type and subtype (#2894).  Stored in the URL so
  // the view survives reload / back-button.  Only meaningful when
  // effectiveTab === 'legislation'.
  const legType = searchParams.get('type') || ''
  const legSubtype = searchParams.get('subtype') || ''
  const setLegType = (next: string) => change({ type: next, subtype: null }) // a subtype belongs to its type
  const setLegSubtype = (next: string) => change({ subtype: next })
  // Advanced "Topic" (named civic-topic catalog) + "Question" (policy-question
  // registry) filters, as the raw id string the <select> binds to.
  const selectedTopicId = searchParams.get('topic_id') || ''
  const selectedCauseId = searchParams.get('cause_id') || ''
  const selectedQuestionId = searchParams.get('question_id') || ''
  const includeFullText = searchParams.get('full_text') === 'true'
  const detailsParam = searchParams.get('jurisdiction_details')
  const jurisdictionDetails = useMemo(() => parseJurisdictionDetails(detailsParam), [detailsParam])
  // #4144: no state in the address means All States, so the filter and the results agree.
  const selectedState = place ? place.stateCode : searchParams.get('state') || stateFromDetails(jurisdictionDetails)
  const [expandedJurisdictions, setExpandedJurisdictions] = useState<Set<number>>(new Set())
  const [expandedOrganizations, setExpandedOrganizations] = useState<Set<string>>(new Set())
  
  // Extract city from jurisdiction details, falling back to a plain ?city=
  // URL param so a Home-built scoped link (e.g. ?city=Tuscaloosa&state=AL)
  // filters results without needing a jurisdiction_details blob.
  const selectedCity = place
    ? (place.city ?? '')
    : jurisdictionDetails.find(j =>
    j.type === 'City' || j.type === 'city' || j.type === 'Place' || j.type === 'place'
  )?.name || searchParams.get('city') || ''

  // Governing-body filter (#2823): ?body= is the source of truth. It only applies with a state
  // and a city, and only when it is one of that place's bodies.
  const { data: bodiesData } = useQuery({
    queryKey: ['meeting-bodies', selectedState, selectedCity],
    queryFn: () => fetchMeetingBodies(selectedState, selectedCity),
    enabled: !place && !!selectedState && !!selectedCity,
    staleTime: 5 * 60 * 1000,
  })
  const placeBodies = selectedState && selectedCity ? bodiesData?.bodies : undefined
  // "Include all of <County>" (#1181): ?county_fips= asks for it, and it is on only while the city's county is known
  // from data and named, so the scope label can always say which county.
  const { data: countyOfData } = useQuery({
    queryKey: ['county-of', selectedState, selectedCity],
    queryFn: () => fetchCountyOf(selectedState, selectedCity),
    enabled: !!selectedState && !!selectedCity,
    staleTime: 60 * 60 * 1000,
  })
  const countyTarget = broadenTarget(countyOfData)
  const countyOn = !!countyTarget && searchParams.get('county_fips') === countyTarget.fips
  const selectedBody = selectedState ? sanitizeBody(searchParams.get('body') || '', selectedCity, placeBodies) : ''
  const selectedBodyLabel = placeBodies?.find((b) => b.body_type === selectedBody)?.body_type_label || ''

  // Debounced query for autocomplete
  const [debouncedQuery, setDebouncedQuery] = useState(query)
  
  const searchInputRef = useRef<HTMLInputElement>(null)
  const searchContainerRef = useRef<HTMLFormElement>(null)

  // Debounce the query for autocomplete (300ms delay)
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(query)
    }, 300)
    
    return () => clearTimeout(timer)
  }, [query])

  // As a section, a pause in typing runs the search, with no need to press the button (#5277).
  useEffect(() => {
    if (!section) return
    const next = liveQuery(query, new URLSearchParams(window.location.search).get('q') || '')
    if (next === undefined) return
    const timer = setTimeout(() => change({ q: next, tab: null }, { replace: true }), LIVE_SEARCH_WAIT_MS)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only typing starts it; Back and links set the box above
  }, [query])

  // Close suggestions dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (searchContainerRef.current && !searchContainerRef.current.contains(event.target as Node)) {
        setShowSuggestions(false);
      }
    };

    if (showSuggestions) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => {
        document.removeEventListener('mousedown', handleClickOutside);
      };
    }
  }, [showSuggestions]);

  // Preview/autocomplete query for search suggestions (uses debounced query)
  const { data: previewResults, isFetching: isFetchingPreview } = useQuery<SearchResponse>({
    queryKey: ['search-preview', debouncedQuery, selectedState, selectedCity],
    queryFn: async () => {
      if (!debouncedQuery || debouncedQuery.length < 2) return null
      
      const params: any = {
        q: debouncedQuery,
        // #4139: at most four types per pause in typing (was nine), so a preview sends at most eight queries.
        types: PREVIEW_TYPES.filter((t) => allowedTypes.includes(t)).join(','),
        limit: 3,
        // Keep preview balanced across types so one high-scoring category never crowds out others.
        per_type: 'true',
      }
      
      if (selectedState) {
        params.state = selectedState
      }
      if (selectedCity) {
        params.city = selectedCity
      }
      
      // Include full text if enabled
      if (includeFullText) {
        params.full_text = 'true'
      }
      
      const response = await api.get('/search/', { params })
      return response.data
    },
    enabled: !section && debouncedQuery.length >= 2 && showSuggestions,
    staleTime: 5000 // Cache for 5 seconds to avoid excessive requests
  })

  // Flat navigable list for keyboard navigation inside the typeahead dropdown
  const previewNavItems = useMemo(() => {
    const qTrim = query.trim()
    if (!qTrim || qTrim.length < 2) return [] as Array<{ kind: 'all' } | { kind: 'result'; url?: string | null }>
    const items: Array<{ kind: 'all' } | { kind: 'result'; url?: string | null }> = [{ kind: 'all' }]
    if (!isFetchingPreview && query === debouncedQuery && previewResults) {
      const sections = ['meetings', 'decisions', 'causes', 'leaders', 'persons', 'organizations', 'bills', 'topics', 'questions'] as const
      for (const sec of sections) {
        const rows = previewResults.results[sec] ?? []
        for (const r of rows.slice(0, 3)) {
          items.push({ kind: 'result', url: r.url })
        }
      }
    }
    return items
  }, [query, debouncedQuery, isFetchingPreview, previewResults])

  // Index offsets for each preview section so active keyboard row highlights accurately
  const previewSectionOffsets = useMemo(() => {
    const offsets: Record<string, number> = {}
    let cursor = 1 // 0 is the "Search all results for ..." row
    if (!previewResults) return offsets
    const sections = ['meetings', 'decisions', 'causes', 'leaders', 'persons', 'organizations', 'bills', 'topics', 'questions'] as const
    for (const sec of sections) {
      offsets[sec] = cursor
      cursor += Math.min((previewResults.results[sec] ?? []).length, 3)
    }
    return offsets
  }, [previewResults])

  const handleSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      setShowSuggestions(false)
      setActiveSuggestionIdx(-1)
      return
    }
    if (!showSuggestions || previewNavItems.length === 0) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActiveSuggestionIdx((prev) => (prev + 1) % previewNavItems.length)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveSuggestionIdx((prev) => (prev <= 0 ? previewNavItems.length - 1 : prev - 1))
    } else if (e.key === 'Enter' && activeSuggestionIdx > 0) {
      const target = previewNavItems[activeSuggestionIdx]
      if (target && target.kind === 'result' && target.url) {
        e.preventDefault()
        setActiveSuggestionIdx(-1)
        openResult(target.url)
      }
    }
  }

  // Advanced-filter dropdown options. Topics = the named civic-topic catalog
  // (/api/topics, sorted most-discussed first); questions = the policy-question
  // registry (/api/policy-question/, featured pinned first). Loaded once and
  // cached — small, fixed lists that back the two Advanced dropdowns.
  const { data: topicOptions } = useQuery<TopicSummary[]>({
    queryKey: ['advanced-filter-topics'],
    queryFn: () => fetchTopics(),
    staleTime: 10 * 60 * 1000,
    enabled: showFilters || Boolean(selectedTopicId) || Boolean(selectedCauseId),
  })
  const { data: questionOptions } = useQuery<PolicyQuestionSummary[]>({
    queryKey: ['advanced-filter-questions'],
    queryFn: () => fetchPolicyQuestions({ limit: 200 }),
    staleTime: 10 * 60 * 1000,
    enabled: showFilters || Boolean(selectedQuestionId),
  })

  // Whether the current inputs constitute a runnable search (query OR a
  // browse-mode filter OR an EIN). Shared by both queries below.
  //
  // NOTE: we deliberately do NOT enable on `selectedTypes.length > 0` —
  // `selectedTypes` defaults to ALL types, so that would auto-run a
  // browse-everything search on a bare `/search` (e.g. when the nav "Search"
  // link is clicked after visiting Home), surfacing stale-looking results with
  // an empty box. Type-only browse modes (Browse Topics/Causes, the Home
  // quick-nav tiles, etc.) always arrive with an explicit `?types=` param, so
  // we gate that mode on the URL param instead of the always-populated state.
  // The box alone until the address holds a search, so home stays short (owner, 2026-12-25).
  const idle = Boolean(section?.quiet) && !asksForSearch(routerLocation.search)
  const searchEnabled =
    (!idle || showFilters) &&
    pickedTypes.length > 0 &&
    (activeQuery.length >= 2 ||
      dates !== null ||
      selectedState !== '' ||
      !!searchParams.get('types') ||
      selectedEin !== '' ||
      selectedTopicId !== '' ||
      selectedCauseId !== '' ||
      selectedQuestionId !== '')

  // Build the shared /search params (everything except per-tab paging). `types`
  // and `limit`/`page` are layered on by each caller.
  const buildSearchParams = (): Record<string, unknown> => {
    const params: Record<string, unknown> = {}
    if (activeQuery) params.q = activeQuery
    if (selectedEin) params.ein = selectedEin
    if (selectedState) params.state = selectedState
    if (selectedCity) params.city = selectedCity
    if (countyOn && countyTarget) params.county_fips = countyTarget.fips
    if (place?.countyFips) params.county_fips = place.countyFips
    if (sortBy && sortBy !== 'relevance') params.sort = sortBy
    if (nteeCategory) params.ntee_code = nteeCategory
    if (orgTypesKey) params.org_type = orgTypesKey
    if (selectedTopicId) params.topic_id = selectedTopicId
    if (selectedCauseId) params.cause_id = selectedCauseId
    if (selectedQuestionId) params.question_id = selectedQuestionId
    if (selectedDocType) params.document_type = selectedDocType
    if (includeFullText) params.full_text = 'true'
    if (selectedBody) params.body_type = selectedBody
    if (dates?.from) params.date_from = dates.from
    if (dates?.to) params.date_to = dates.to
    return params
  }

  // Tab counts — ONE lightweight call across all selected types, used only to
  // build the results tab bar (which tabs exist + their totals). The query key
  // deliberately omits page/active tab, so paging or switching tabs reuses the
  // cached counts; only a changed query/filter set refetches. limit=1 keeps the
  // per-type fetch minimal — we only consume `type_totals`, not the rows.
  const { data: tabCountsData, isLoading: isCountsLoading } = useQuery<SearchResponse>({
    queryKey: ['search-tab-counts', activeQuery, [...selectedTypes].sort().join(','), selectedState, selectedCity, place?.countyFips, countyOn, sortBy, nteeCategory, orgTypesKey, selectedTopicId, selectedCauseId, selectedQuestionId, selectedDocType, selectedEin, includeFullText, selectedBody, dates?.from, dates?.to],
    queryFn: async () => {
      if (!searchEnabled) return null
      // #4139: counts only (no row searches or snippets); fetchTabCounts asks for the few types the API can't count
      // that way with the old limit=1 call, so the tabs and their real totals are unchanged.
      // Real per-sub-type org counts for the Filters' organization-type list (#1221).
      const extra: Record<string, unknown> = selectedTypes.includes('organizations') ? { facets: 'org_type' } : {}
      const data = await fetchTabCounts(
        async (params) => (await api.get('/search/', { params })).data,
        buildSearchParams(),
        selectedTypes,
        extra,
      )
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- same untyped response the old api.get returned
      return data as any
    },
    enabled: !!searchEnabled,
    placeholderData: keepPreviousData,
  })

  // --- Result tabs ---------------------------------------------------------
  // One tab per selected type that actually returned hits, in RESULT_TABS order
  // (Decisions first). Counts come straight from the counts call's per-type
  // type_totals — no fabricated numbers. `effectiveTab` is the user's selection
  // when it's still available, else the first available tab.
  // Legislation browse queries (#2894) — run when the user has the Legislation
  // tab selected.  Facets are fetched once per state/city; results are paged.
  const isLegTab = activeTab === 'legislation' && !dates && !activeQuery
  const { data: legFacets } = useQuery<LegislationFacets>({
    queryKey: ['legislation-facets', selectedState, selectedCity],
    queryFn: () => fetchLegislationFacets({ state: selectedState || undefined, city: selectedCity || undefined }),
    enabled: isLegTab,
    staleTime: 5 * 60 * 1000,
  })
  const { data: legResults, isLoading: isLegLoading } = useQuery<LegislationResponse>({
    queryKey: ['legislation', legType, legSubtype, selectedState, selectedCity, currentPage],
    queryFn: () =>
      fetchLegislation({
        type: legType || undefined,
        subtype: legSubtype || undefined,
        state: selectedState || undefined,
        city: selectedCity || undefined,
        limit: 20,
        page: currentPage,
      }),
    enabled: isLegTab,
    placeholderData: keepPreviousData,
  })

  // #4162: a type asked for whose count didn't come back (it took too long) keeps its tab, shown "—"; a real 0
  // still hides it. The Legislation tab is always available (a browse interface with no entry in type_totals).
  const countTotals = tabCountsData?.type_totals as Record<string, number | undefined> | undefined
  // Local laws has its own browse list with no date or keyword filter, so it steps aside while either is set (#4268).
  const { tabs: availableTabs, counts: tabCounts } = buildResultTabs(
    dates || activeQuery ? RESULT_TABS.filter((t) => t.key !== 'legislation') : RESULT_TABS,
    selectedTypes,
    countTotals,
    !!tabCountsData,
  )
  const availableTabKeys: string[] = availableTabs.map((t) => t.key)
  // The Organizations tab names its sub-type scope when ?org_type= narrows it
  // ("Nonprofits", "Places of worship") — scope-label rule (#1221).
  // The Legislation tab names the active type/subtype scope (#2894).
  const tabLabel = (key: string, label: string): string => {
    if (key === 'organizations' && orgTypesKey) return orgTypesLabel(orgTypes)
    if (key === 'legislation' && (legType || legSubtype)) {
      const tEntry = legFacets?.types.find((t) => t.item_type === legType)
      const sEntry = tEntry?.subtypes.find((s) => s.item_subtype === legSubtype)
      return legislationScopeLabel({
        typeFacet: tEntry,
        subtypeFacet: sEntry,
        state: selectedState,
        city: selectedCity,
      })
    }
    return label
  }
  // Default to the first tab, in RESULT_TABS order (Decisions first), that has results (#4567). The headline counts
  // only the tab shown, so it always matches the list under it.
  const effectiveTab = availableTabKeys.includes(activeTab) ? activeTab : defaultTab(availableTabKeys, tabCounts)
  // As a section, unless the reader picked one list, every kind shows together, a few of each (#5277). Local laws are
  // browsed, not searched by word, so they keep their own list.
  const searchedKeys = availableTabKeys.filter((k) => k !== 'legislation')
  const isAll = Boolean(section) && searchedKeys.length > 1 && !availableTabKeys.includes(activeTab)
  /** The one list on screen; none in the All view. */
  const listTab = isAll ? '' : effectiveTab
  // Local laws are browsed, not searched by word, so they can still be open when no word matched.
  // A type whose count didn't come back keeps its tab (#4162), so a zero total with such a type is not "nothing found".
  const nothingFound = !isLegTab && !isCountsLoading && tabCountsData?.total_results === 0 && !hasUncountedType(selectedTypes, countTotals)
  const placesHandoff = placesHandoffMode({
    effectiveTab,
    requestedTab: activeTab,
    selectedTypes,
    typesNarrowed,
    jurisdictionsTotal: tabCountsData
      ? ((tabCountsData.type_totals as Record<string, number | undefined> | undefined)?.jurisdictions ?? 0)
      : undefined,
    q: activeQuery,
  })

  // Active-tab results — fetches ONLY the active tab's type, so `page`/`limit`
  // paginate within that single type instead of across a mixed result set.
  const { data: wordResults, isLoading: isSearching, error, refetch: refetchResults, isFetching: isRefetchingResults } = useQuery<SearchResponse>({
    queryKey: ['unified-search', activeQuery, effectiveTab, selectedState, selectedCity, place?.countyFips, countyOn, currentPage, sortBy, nteeCategory, orgTypesKey, selectedTopicId, selectedCauseId, selectedQuestionId, selectedDocType, selectedEin, includeFullText, selectedBody, dates?.from, dates?.to],
    queryFn: async () => {
      if (!effectiveTab) return null
      const params: Record<string, unknown> = { ...buildSearchParams(), types: effectiveTab, limit: 20, page: currentPage }
      // Org facet → exact org total, clamped server-side to the reachable candidate
      // cap, for the pager (#1221). No extra cost: this call only starts once the
      // tab-counts call (same facet) has returned, so the facet is already cached.
      if (effectiveTab === 'organizations') params.facets = 'org_type'

      // Trace the search data-load. Low-cardinality attributes only — query
      // length/presence and enum-ish facets, never the raw query string.
      return withSpan(
        'search.fetch',
        async () => {
          const response = await api.get('/search/', { params })
          return response.data
        },
        {
          'search.q.length': activeQuery ? activeQuery.length : 0,
          'search.has_query': !!activeQuery,
          'search.has_state': !!selectedState,
          'search.has_ein': !!selectedEin,
          'search.tab': effectiveTab,
          'search.page': currentPage,
        },
      )
    },
    // Skip the search API when on the Legislation browse tab — it has its own
    // separate query (legResults) and the search API has no 'legislation' type.
    enabled: !!searchEnabled && !!effectiveTab && effectiveTab !== 'legislation',
    // Keep the prior tab/page on screen while the next loads, so paging and
    // tab-switching don't blank the list to a full-page spinner.
    placeholderData: keepPreviousData,
  })

  // Local laws have their own list, so the last tab's rows and numbers must not stand under its name (#4267).
  const searchResults = isLegTab ? NO_ROWS : wordResults

  // When the backend parses a "<city> <state>" query into an explicit place
  // scope (e.g. typing "atlanta georgia" -> state=GA, city=Atlanta), mirror that
  // scope into the UI filters + URL so the scope chips, query box, and results
  // stay in lockstep and the scope survives refresh / back-button (per the
  // site-wide scope-label rule). Idempotent: once state/city are set the next
  // request passes them explicitly, the backend stops auto-detecting, and this
  // effect no-ops.
  useEffect(() => {
    const f = searchResults?.filters
    if (place || !f?.auto_detected_place) return
    const detectedState = f.state || ''
    const detectedCity = f.city || ''
    const residualQ = searchResults?.query || ''
    if (
      selectedState === detectedState &&
      selectedCity === detectedCity &&
      activeQuery === residualQ
    ) {
      return
    }
    // Replaced, not added: going back to the words as typed would only bring the reader here again.
    change({ q: residualQ, state: detectedState || searchParams.get('state'), city: detectedCity }, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchResults])

  // Changing the state or city clears ?body=; a body that isn't in the place's list is dropped too.
  const placeKey = `${selectedState}|${selectedCity}`
  const prevPlaceKey = useRef(placeKey)
  useEffect(() => {
    const placeChanged = prevPlaceKey.current !== placeKey
    prevPlaceKey.current = placeKey
    const raw = searchParams.get('body') || ''
    if (!raw) return
    if (placeChanged || sanitizeBody(raw, selectedState ? selectedCity : '', placeBodies) !== raw) {
      setSearchParams(
        (prev) => {
          const p = new URLSearchParams(prev)
          p.delete('body')
          p.delete('page')
          return p
        },
        { replace: true },
      )
    }
  }, [placeKey, placeBodies, searchParams, selectedState, selectedCity, setSearchParams])

  /**
   * Choose a state (#4144), or All States (''). The old state's city, county and body go with it.
   */
  const changeState = (next: string) => {
    setShowSuggestions(false)
    if (place) return widen(next)
    setSearchParams((prev) => withStateFilter(prev, next, query))
  }

  const removeCity = () =>
    place ? widen(selectedState) : change({ city: null, county: null, county_fips: null, body: null, jurisdiction_details: null })

  /** Choose a body (#2823). */
  const changeBody = (next: string) => change({ body: next }, { replace: true })

  /** Reorder the results in place (#1009). */
  const changeSort = (next: string) => change({ sort: next === 'relevance' ? null : next }, { replace: true })

  const changeTypes = (types: string[]) => change({ types: typesParam(types, allowedTypes), tab: null })

  const handleSearch = (e?: React.FormEvent) => {
    e?.preventDefault()
    setShowSuggestions(false)
    change({ q: query.trim(), tab: null }) // new words start on the tab with the most results
  }

  const handlePageChange = (newPage: number) => {
    // The tab is written down too, so the page number stays with the list it counts.
    change({ tab: effectiveTab, page: newPage > 1 ? String(newPage) : null })
    toTop()
  }

  const selectTab = (key: string | null) => {
    change({ tab: key })
    toTop()
  }

  const handleViewAllCategory = (category: string) => {
    setShowSuggestions(false)
    change({ q: query.trim(), types: category, tab: null })
  }

  const toggleType = (type: string) => {
    const now = askedTypes(new URLSearchParams(window.location.search))
    changeTypes(now.includes(type) ? now.filter((t) => t !== type) : [...now, type])
  }

  /** Only the words stay. */
  const clearAllFilters = () => setSearchParams(query.trim() ? { q: query.trim() } : {})

  /** Clears the non-place chips shown under the search box while keeping the query and header place scope. */
  const clearNonPlaceFilters = () => {
    const kept: Record<string, string> = {}
    if (query.trim()) kept.q = query.trim()
    if (selectedState) kept.state = selectedState
    if (selectedCity) kept.city = selectedCity
    setSearchParams(kept)
  }

  // --- Filters in force ----------------------------------------------------
  // Active state/city live in the shared header toggle and the results summary line (#5123); non-place filters
  // (plus county-broaden when active) appear as removable chips here and increment the Filters button badge.
  const countyChip: FilterChip[] =
    selectedCity && countyOn && countyTarget
      ? [{ key: 'county', label: `${selectedCity} and all of ${countyTarget.label}`, remove: () => change({ county_fips: null, page: null }) }]
      : []
  const chip = (key: string, on: boolean, label: string, patch: SearchPatch): FilterChip[] =>
    on ? [{ key, label, remove: () => change(patch) }] : []
  const otherChips: FilterChip[] = [
    ...chip('dates', dates !== null, dates ? rangeLabel(dates) : '', { date_from: null, date_to: null }),
    ...chip('body', !!selectedBody, `Held by: ${selectedBodyLabel || selectedBody}`, { body: null }),
    ...chip('details', jurisdictionDetails.length > 0, `${jurisdictionDetails.length} levels of government`, { jurisdiction_details: null }),
    ...chip('types', typesNarrowed, `Showing: ${typesLabel(pickedTypes)}`, { types: null, tab: null }),
    ...chip('ein', !!selectedEin, `Organization EIN ${formatEin(selectedEin)}`, { ein: null }),
    ...chip('org_type', !!orgTypesKey, `Organization type: ${orgTypesLabel(orgTypes)}`, { org_type: null }),
    ...chip('ntee', !!nteeCategory, `Organization cause: ${NTEE_LABELS[nteeCategory] ?? nteeCategory}`, { ntee: null }),
    ...chip('document_type', !!selectedDocType, `Documents: ${DOC_TYPE_LABELS[selectedDocType] ?? selectedDocType}`, { document_type: null }),
    ...chip('topic_id', !!selectedTopicId, `Topic: ${(topicOptions ?? []).find((t) => String(t.topic_id) === selectedTopicId)?.name ?? selectedTopicId}`, { topic_id: null }),
    ...chip('cause_id', !!selectedCauseId, `Cause: ${CAUSE_OPTIONS.find((c) => c.id === selectedCauseId)?.label ?? selectedCauseId}`, { cause_id: null }),
    ...chip('question_id', !!selectedQuestionId, `Question: ${(questionOptions ?? []).find((qn) => qn.question_id === selectedQuestionId)?.canonical_text ?? selectedQuestionId}`, { question_id: null }),
    ...chip('full_text', includeFullText, 'Full text', { full_text: null }),
    ...chip('sort', sortBy !== 'relevance', `Sorted: ${SORT_LABELS[sortBy] ?? sortBy}`, { sort: null }),
  ]
  const filterChips = [...countyChip, ...otherChips]

  const toggleJurisdictionExpansion = (index: number) => {
    setExpandedJurisdictions(prev => {
      const newSet = new Set(prev)
      if (newSet.has(index)) {
        newSet.delete(index)
      } else {
        newSet.add(index)
      }
      return newSet
    })
  }

  const toggleOrganizationExpansion = (ein: string) => {
    setExpandedOrganizations(prev => {
      const newSet = new Set(prev)
      if (newSet.has(ein)) {
        newSet.delete(ein)
      } else {
        newSet.add(ein)
      }
      return newSet
    })
  }

  // Auto-expand organization when EIN is specified in URL
  useEffect(() => {
    if (selectedEin && searchResults?.results?.organizations) {
      // Check if the organization with this EIN is in the results
      const hasOrg = searchResults.results.organizations.some(
        (org: any) => org.metadata?.ein === selectedEin
      )
      if (hasOrg) {
        setExpandedOrganizations(new Set([selectedEin]))
      }
    }
  }, [selectedEin, searchResults])

  const getTypeIcon = (type: string) => {
    // Handle both singular and plural forms
    const normalizedType = type.replace(/s$/, '')
    
    switch (normalizedType) {
      case 'person':
      case 'leader':
        return <UserIcon className="h-5 w-5" />
      case 'meeting':
        return <CalendarIcon className="h-5 w-5" />
      case 'organization':
        return <BuildingOfficeIcon className="h-5 w-5" />
      case 'cause':
        return <HeartIcon className="h-5 w-5" />
      case 'bill':
        return <DocumentTextIcon className="h-5 w-5" />
      case 'legislation':
        return <ScaleIcon className="h-5 w-5" />
      case 'meeting_document':
        return <DocumentTextIcon className="h-5 w-5" />
      case 'document':
        return <DocumentMagnifyingGlassIcon className="h-5 w-5" />
      case 'topic':
        return <ChatBubbleBottomCenterTextIcon className="h-5 w-5" />
      case 'decision':
        return <ScaleIcon className="h-5 w-5" />
      case 'question':
        return <QuestionMarkCircleIcon className="h-5 w-5" />
      case 'grant':
        return <BanknotesIcon className="h-5 w-5" />
      // 'grant_opportunities' normalizes to 'grant_opportunitie' (trailing 's' stripped);
      // match both the singular result type and the de-pluralized facet name.
      case 'grant_opportunity':
      case 'grant_opportunitie':
        return <MegaphoneIcon className="h-5 w-5" />
      case 'new': // 'news', with the trailing 's' taken off
        return <NewspaperIcon className="h-5 w-5" />
      case 'newsletter':
        return <EnvelopeIcon className="h-5 w-5" />
      case 'jurisdiction':
        return <MapPinIcon className="h-5 w-5" />
      default:
        return null
    }
  }

  const getTypeColor = (type: string) => {
    // Handle both singular and plural forms
    const normalizedType = type.replace(/s$/, '')
    
    switch (normalizedType) {
      case 'leader':
        return 'bg-blue-100 text-blue-700 border-blue-200'
      case 'person':
        return 'bg-sky-100 text-sky-700 border-sky-200'
      case 'meeting':
        return 'bg-green-100 text-green-700 border-green-200'
      case 'organization':
        return 'bg-purple-100 text-purple-700 border-purple-200'
      case 'cause':
        return 'bg-pink-100 text-pink-700 border-pink-200'
      case 'bill':
        return 'bg-indigo-100 text-indigo-700 border-indigo-200'
      case 'document':
        return 'bg-cyan-100 text-cyan-700 border-cyan-200'
      case 'topic':
        return 'bg-teal-100 text-teal-700 border-teal-200'
      case 'decision':
        return 'bg-amber-100 text-amber-700 border-amber-200'
      case 'question':
        return 'bg-violet-100 text-violet-700 border-violet-200'
      case 'grant':
        return 'bg-emerald-100 text-emerald-700 border-emerald-200'
      case 'grant_opportunity':
      case 'grant_opportunitie':
        return 'bg-rose-100 text-rose-700 border-rose-200'
      case 'news':
        return 'bg-red-100 text-red-700 border-red-200'
      case 'newsletter':
        return 'bg-lime-100 text-lime-800 border-lime-200'
      case 'jurisdiction':
        return 'bg-orange-100 text-orange-700 border-orange-200'
      default:
        return 'bg-gray-100 text-gray-700 border-gray-200'
    }
  }

  // Map a decision/meeting search result into the shared Browse-Topics StoryCard
  // shape, so search renders the SAME rich card (YouTube preview + stat chips)
  // used on Browse Topics. Every value is real metadata — no fabricated stats.
  const toStoryCard = (result: SearchResult): RenderCard => {
    const md = (result.metadata ?? {}) as Record<string, unknown>
    const num = (v: unknown) => (v == null || v === 'null' ? NaN : Number(v))
    const stats: RenderCard['stats'] = []
    const cv = num(md.competing_views_count)
    if (Number.isFinite(cv) && cv > 0) {
      stats.push({ v: String(cv), l: 'Views raised', tone: 'amber' })
    }
    const vy = num(md.votes_yes)
    const vn = num(md.votes_no)
    if ((Number.isFinite(vy) || Number.isFinite(vn)) && !(vy === 0 && vn === 0)) {
      stats.push({ v: `${Number.isFinite(vy) ? vy : 0}–${Number.isFinite(vn) ? vn : 0}`, l: 'Vote' })
    }
    if (stats.length === 0 && md.outcome && String(md.outcome) !== 'null') {
      stats.push({ v: String(md.outcome), l: 'Outcome' })
    }
    const dateStr = (md.meeting_date ?? md.date ?? md.event_date) as string | undefined
    let when = ''
    if (dateStr) {
      const d = new Date(`${dateStr}T00:00:00`)
      if (!Number.isNaN(d.getTime())) when = d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
    }
    return {
      h: result.title,
      stats,
      juris: (md.jurisdiction as string) || (md.meeting_name as string) || result.subtitle || '',
      when,
      url: result.url || undefined,
      stateCode: (md.state_code as string) || undefined,
      videoId: (md.video_id as string) || (md.meeting_video_id as string) || undefined,
      date: dateStr || undefined,
      kind: inferThumbnailKind(`${result.title} ${(result.description ?? '').replace(/<\/?mark>/g, '')}`, result.type === 'decision' ? 'decision' : 'meeting'),
      // Matched-passage excerpt so a decision/meeting tile shows *why* it surfaced
      // for the active query/filter. The backend wraps the matched terms in literal
      // <mark>…</mark> markers (ts_headline) which highlightSnippet renders as
      // highlighted, React-escaped segments. In plain browse mode the description
      // carries no markers, so it renders as a normal context line.
      excerpt: result.description ? highlightSnippet(result.description) : undefined,
      // Speaker slugs from the result metadata → parsed Speakers for the compact
      // "Voices" attribution row. Absent/non-array ⇒ undefined (never fabricated).
      speakers: Array.isArray(md.speakers)
        ? (md.speakers as string[]).map(parseSpeaker)
        : undefined,
    }
  }

  // 3-column StoryCard grid (matches Browse Topics) for decision/meeting results.
  /** Card for a single legislative item from /api/legislation (#2894). */
  const LegislationCard = ({ item }: { item: LegislationItem }) => {
    const statusColors: Record<string, string> = {
      enacted: 'bg-green-100 text-green-700',
      passed: 'bg-green-100 text-green-700',
      signed: 'bg-green-100 text-green-700',
      vetoed: 'bg-red-100 text-red-700',
      failed: 'bg-red-100 text-red-700',
      pending: 'bg-yellow-100 text-yellow-700',
      introduced: 'bg-blue-100 text-blue-700',
    }
    const statusClass = item.status ? (statusColors[item.status.toLowerCase()] ?? 'bg-gray-100 text-gray-600') : 'bg-gray-100 text-gray-600'
    return (
      <Link
        to={item.url}
        className="block bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md hover:border-gray-300 transition-all"
      >
        <div className="flex items-start justify-between gap-3 mb-1">
          <span className="text-xs font-mono text-gray-500">{item.identifier}</span>
          {item.status && (
            <span className={`text-xs font-semibold px-2 py-0.5 rounded-full whitespace-nowrap ${statusClass}`}>
              {item.status.charAt(0).toUpperCase() + item.status.slice(1)}
            </span>
          )}
        </div>
        <p className="text-sm font-medium text-gray-900 line-clamp-2 mb-2">{item.title}</p>
        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-gray-500">
          {item.jurisdiction_name && <span>{item.jurisdiction_name}</span>}
          {item.final_action_date && (
            <span>
              {new Date(`${item.final_action_date}T00:00:00`).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
            </span>
          )}
          {!item.final_action_date && item.introduced_date && (
            <span>
              Introduced{' '}
              {new Date(`${item.introduced_date}T00:00:00`).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
            </span>
          )}
        </div>
      </Link>
    )
  }

  const StoryResultGrid = ({ results }: { results: SearchResult[] }) => (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {results.map((result, idx) => (
        <StoryCard
          key={result.url || idx}
          card={toStoryCard(result)}
          lens={isDisputedMetadata(result.metadata) ? CONTESTED_LENS : DECISION_LENS}
          saved={false}
          onToggleSave={() => {}}
          onOpen={() => openResult(result.url)}
        />
      ))}
    </div>
  )

  // Map a transcript (document) search result into a StoryCard, carrying the
  // highlighted matched passage as the card excerpt so the tile still shows
  // *why* it matched (the discussion itself), not just the meeting title.
  const toTranscriptCard = (result: SearchResult): RenderCard => {
    const md = (result.metadata ?? {}) as Record<string, unknown>
    const dateStr = (md.date ?? md.event_date ?? md.meeting_date) as string | undefined
    let when = ''
    if (dateStr) {
      const d = new Date(`${dateStr}T00:00:00`)
      if (!Number.isNaN(d.getTime())) when = d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
    }
    return {
      h: result.title,
      stats: [],
      juris: (md.jurisdiction as string) || result.subtitle || '',
      when,
      url: result.url || undefined,
      stateCode: (md.state_code as string) || undefined,
      videoId: (md.video_id as string) || undefined,
      date: dateStr || undefined,
      kind: inferThumbnailKind(`${result.title} ${(result.description ?? '').replace(/<\/?mark>/g, '')}`, 'meeting'),
      excerpt: result.description ? highlightSnippet(result.description) : undefined,
    }
  }

  // News story (#1941): the headline carries the <mark>ed match; publisher · place, date, and an outside link.
  const toNewsCard = (result: SearchResult): RenderCard => {
    const f = newsToCardFields(result)
    return {
      h: f.h,
      stats: [],
      juris: f.juris,
      when: f.when,
      url: f.url,
      stateCode: f.stateCode,
      date: f.date,
      kind: inferThumbnailKind(f.h, 'meeting'),
      excerpt: f.excerptText ? highlightSnippet(f.excerptText) : undefined,
    }
  }

  const NewsResultGrid = ({ results }: { results: SearchResult[] }) => (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {results.map((result, idx) => (
        <StoryCard
          key={result.url || idx}
          card={toNewsCard(result)}
          lens={NEWS_LENS}
          saved={false}
          onToggleSave={() => {}}
          onOpen={() => openResult(result.url)}
        />
      ))}
    </div>
  )

  // 3-column preview-tile grid (matches Browse Topics) for transcript results —
  // YouTube still + cyan "Transcript" badge + the highlighted passage.
  const TranscriptResultGrid = ({ results }: { results: SearchResult[] }) => (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {results.map((result, idx) => (
        <StoryCard
          key={result.url || idx}
          card={toTranscriptCard(result)}
          lens={TRANSCRIPT_LENS}
          saved={false}
          onToggleSave={() => {}}
          onOpen={() => openResult(result.url)}
        />
      ))}
    </div>
  )

  const ResultCard = ({ result }: { result: SearchResult }) => {
    const resultType = result.result_type ?? result.type
    // Unanalyzed meetings (raw transcripts) are surfaced in the Meetings tab
    // alongside AI-analyzed ones. They carry metadata.analysis_pending === true,
    // have NO event_meeting_id, an EXTERNAL YouTube `url`, and a transcript
    // snippet (with <mark> highlights) in `description`. Analyzed meetings keep
    // their internal /meetings/{id} drilldown and rich summary — unchanged.
    const isMeetingPending =
      resultType === 'meeting' && result.metadata?.analysis_pending === true
    // Decision and meeting results may carry a YouTube id for their meeting
    // recording; when present we render a compact still in the right rail.
    // MeetingThumbnail itself returns nothing on a falsy/404 id, so no-recording
    // results render exactly as before.
    const meetingVideoId =
      (resultType === 'decision' || resultType === 'meeting')
        ? (result.metadata?.video_id as string | undefined)
        : undefined
    // Highlighted matched-passage snippet (shared module helper).
    const renderSnippet = highlightSnippet
    return (
    <div
      className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow"
    >
      <div className="flex items-start gap-3">
        {/* Leaders / officials show their photo (or a letter avatar) in the
            left slot where the generic type icon would otherwise sit. */}
        {resultType === 'leader' ? (
          <div className="relative w-12 h-12 flex-shrink-0">
            {result.metadata?.photo_url ? (
              <img
                src={result.metadata.photo_url}
                alt={result.title}
                className="w-12 h-12 rounded-full object-cover bg-gray-100 border border-gray-200"
                onError={(e) => {
                  e.currentTarget.style.display = 'none'
                  const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                  if (fallback) fallback.style.display = 'flex'
                }}
              />
            ) : null}
            <div
              className="w-12 h-12 rounded-full items-center justify-center text-white text-lg font-bold"
              style={{
                backgroundColor: '#2F5D62',
                display: result.metadata?.photo_url ? 'none' : 'flex',
              }}
            >
              {result.title.charAt(0)}
            </div>
          </div>
        ) : (
          <div className={`p-2 rounded-lg border ${getTypeColor(resultType)}`}>
            {getTypeIcon(resultType)}
          </div>
        )}

        <div className="flex-1">
          <div className="flex items-start justify-between gap-2">
            <div className="flex-1">
              {/* External-url results (e.g. opportunities → grants.gov) render
                  the title as a real anchor that opens in a new tab, since the
                  url is not an internal App.tsx route. Internal results keep the
                  click-to-route behavior via openResult(). */}
              {isExternalUrl(result.url) ? (
                <a
                  href={result.url as string}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="font-semibold text-gray-900 mb-1 inline-flex items-center gap-1 cursor-pointer hover:text-blue-600"
                >
                  {result.title}
                  <span aria-hidden="true" className="text-xs text-gray-500">↗</span>
                </a>
              ) : (
                <h3
                  onClick={() => openResult(result.url)}
                  className={`font-semibold text-gray-900 mb-1 ${
                    result.url ? 'cursor-pointer hover:text-blue-600' : ''
                  }`}
                >
                  {result.title}
                </h3>
              )}
              <p className="text-sm text-gray-600 mb-2">{result.subtitle}</p>
            </div>
            
            {/* Logo for organizations */}
            {result.type === 'organization' && (
              result.metadata?.logo_url ? (
                <img 
                  src={result.metadata.logo_url} 
                  alt={result.title}
                  className="w-12 h-12 rounded object-contain flex-shrink-0 bg-gray-100 border border-gray-200"
                  onError={(e) => {
                    e.currentTarget.style.display = 'none'
                    const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                    if (fallback) fallback.style.display = 'flex'
                  }}
                />
              ) : null
            )}
            {result.type === 'organization' && (
              <div
                className="w-12 h-12 rounded flex items-center justify-center text-white text-lg font-bold flex-shrink-0"
                style={{
                  backgroundColor: '#52796F',
                  display: result.metadata?.logo_url ? 'none' : 'flex'
                }}
              >
                {result.title.charAt(0)}
              </div>
            )}

          </div>
          
          {/* Unanalyzed meetings carry a raw transcript snippet in
              `description` with the matched passage wrapped in literal
              <mark>…</mark> markers (ts_headline) — same convention as the
              `document` result type. Reuse renderSnippet so highlights show and
              the transcript body stays React-escaped (no
              dangerouslySetInnerHTML). Analyzed meetings keep the plain summary. */}
          {/* Both transcript snippets (ts_headline over the body) AND analyzed
              meeting summaries (ts_headline over the AI summary) carry the matched
              passage wrapped in literal <mark>…</mark> markers, so the card shows
              WHY the result matched. renderSnippet splits on the markers and React-
              escapes every segment (no dangerouslySetInnerHTML); it's a no-op for
              descriptions without markers, so all other result types are unchanged. */}
          <p className="text-sm text-gray-500 line-clamp-3 mb-2">{renderSnippet(result.description || '')}</p>

          {/* Neutral quick links for officials (#5018): meetings where they spoke & news stories mentioning them. */}
          {resultType === 'leader' && result.title && (() => {
            const base = new URLSearchParams({ q: result.title })
            if (result.metadata?.state_code) base.set('state', String(result.metadata.state_code))
            const listHref = (types: string) => {
              const search = `?${new URLSearchParams({ ...Object.fromEntries(base), types }).toString()}`
              return section ? { search, hash: SEARCH_HASH } : `/search${search}`
            }
            const meetingsHref = listHref('meetings')
            const newsHref = listHref('news')
            return (
              <div className="flex flex-wrap items-center gap-3 mb-2 text-xs">
                <Link
                  to={meetingsHref}
                  onClick={(e) => e.stopPropagation()}
                  className="font-medium text-primary-700 hover:text-primary-800 hover:underline"
                >
                  Meetings
                </Link>
                <Link
                  to={newsHref}
                  onClick={(e) => e.stopPropagation()}
                  className="font-medium text-primary-700 hover:text-primary-800 hover:underline"
                >
                  News
                </Link>
              </div>
            )
          })()}
          
          {/* Mission statement for organizations */}
          {result.type === 'organization' && result.metadata?.mission && (
            <div className="mt-2 mb-2 p-3 bg-blue-50 border-l-4 border-blue-400 rounded">
              <p className="text-sm text-gray-700 italic">
                <span className="font-semibold text-blue-900">Mission: </span>
                {result.metadata.mission}
              </p>
            </div>
          )}
          
          {/* Website link for organizations */}
          {result.type === 'organization' && result.metadata?.website && (
            <a
              href={result.metadata.website}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-sm text-blue-600 hover:text-blue-800 hover:underline inline-flex items-center gap-1 mb-2"
            >
              🔗 {result.metadata.website}
            </a>
          )}
          
          {/* Additional metadata for organizations */}
          {result.type === 'organization' && result.metadata && (
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              {result.metadata.ein && (
                <span className="px-2 py-1 bg-gray-100 text-gray-700 rounded">
                  EIN: {result.metadata.ein}
                </span>
              )}
              {Number(result.metadata.revenue) > 0 && (
                <span className="px-2 py-1 bg-green-100 text-green-700 rounded">
                  💰 Revenue: {formatCurrency(result.metadata.revenue)}
                  {result.metadata.tax_year && ` (${result.metadata.tax_year})`}
                </span>
              )}
              {Number(result.metadata.assets) > 0 && (
                <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded">
                  📊 Assets: {formatCurrency(result.metadata.assets)}
                  {result.metadata.tax_year && ` (${result.metadata.tax_year})`}
                </span>
              )}
              {result.metadata.causes && result.metadata.causes.length > 0 && (
                <span className="px-2 py-1 bg-purple-100 text-purple-700 rounded">
                  🏷️ {result.metadata.causes.slice(0, 3).join(', ')}
                </span>
              )}
            </div>
          )}
          
          {/* Expandable details for organizations */}
          {result.type === 'organization' && result.metadata?.ein && (
            <div className="mt-3">
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  toggleOrganizationExpansion(result.metadata.ein)
                }}
                className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900 font-medium"
              >
                {expandedOrganizations.has(result.metadata.ein) ? (
                  <ChevronUpIcon className="h-4 w-4" />
                ) : (
                  <ChevronDownIcon className="h-4 w-4" />
                )}
                {expandedOrganizations.has(result.metadata.ein) ? 'Hide' : 'Show'} Details
              </button>
              
              {expandedOrganizations.has(result.metadata.ein) && (
                <div className="mt-3 space-y-3 border-t pt-3">
                  {/* Financials Section */}
                  <div>
                    <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
                      💰 Financial Information
                      {result.metadata.tax_year && (
                        <span className="text-xs text-gray-500 font-normal">(Tax Year {result.metadata.tax_year})</span>
                      )}
                    </h4>
                    
                    {/* Check if ANY financial data exists */}
                    {!result.metadata.revenue && !result.metadata.assets && !result.metadata.income ? (
                      <div className="bg-amber-50 p-4 rounded border border-amber-200 text-sm">
                        <p className="text-amber-800 mb-2">
                          <span className="font-semibold">📊 Form 990 data not yet available</span>
                        </p>
                        <p className="text-amber-700 text-xs">
                          Financial information from IRS Form 990 filings is being enriched. 
                          Check back later or visit{' '}
                          <a 
                            href={`https://projects.propublica.org/nonprofits/organizations/${result.metadata.ein}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="underline hover:text-amber-900"
                          >
                            ProPublica Nonprofit Explorer
                          </a>
                          {' '}for current data.
                        </p>
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
                        <div className="bg-green-50 p-3 rounded border border-green-200">
                          <div className="text-xs text-green-700 font-medium mb-1">Total Revenue</div>
                          <div className="text-lg font-bold text-green-900">
                            {result.metadata.revenue !== null && result.metadata.revenue !== undefined 
                              ? formatCurrency(result.metadata.revenue) 
                              : <span className="text-sm text-gray-500">Pending</span>}
                          </div>
                        </div>
                        <div className="bg-blue-50 p-3 rounded border border-blue-200">
                          <div className="text-xs text-blue-700 font-medium mb-1">Total Assets</div>
                          <div className="text-lg font-bold text-blue-900">
                            {result.metadata.assets !== null && result.metadata.assets !== undefined 
                              ? formatCurrency(result.metadata.assets) 
                              : <span className="text-sm text-gray-500">Pending</span>}
                          </div>
                        </div>
                        <div className="bg-purple-50 p-3 rounded border border-purple-200">
                          <div className="text-xs text-purple-700 font-medium mb-1">Net Income</div>
                          <div className="text-lg font-bold text-purple-900">
                            {result.metadata.income !== null && result.metadata.income !== undefined 
                              ? formatCurrency(result.metadata.income) 
                              : <span className="text-sm text-gray-500">Pending</span>}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                  
                  {/* Board Members Section - Placeholder */}
                  <div>
                    <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
                      👥 Board Members
                    </h4>
                    <div className="bg-gray-50 p-3 rounded border border-gray-200 text-sm text-gray-600">
                      Board member information coming soon
                    </div>
                  </div>
                  
                  {/* Grants Section - Placeholder */}
                  <div>
                    <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-1">
                      📜 Recent Grants
                    </h4>
                    <div className="bg-gray-50 p-3 rounded border border-gray-200 text-sm text-gray-600">
                      Grant information coming soon
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Grant-specific metadata badges (amount, grantor location, tax year) */}
          {resultType === 'grant' && result.metadata && (
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              {result.metadata.amount !== null && result.metadata.amount !== undefined && (
                <span className="px-2 py-1 bg-emerald-100 text-emerald-700 rounded">
                  💰 {formatCurrency(result.metadata.amount)}
                </span>
              )}
              {(result.metadata.city || result.metadata.state_code) && (
                <span className="px-2 py-1 bg-gray-100 text-gray-700 rounded">
                  📍 {formatCityState(result.metadata.city, result.metadata.state_code)}
                </span>
              )}
              {result.metadata.tax_year && (
                <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded">
                  📅 Tax Year {result.metadata.tax_year}
                </span>
              )}
              {result.metadata.source_url && (
                <a
                  href={result.metadata.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="px-2 py-1 bg-gray-100 text-blue-600 hover:text-blue-800 hover:underline rounded inline-flex items-center gap-1"
                >
                  🔗 Source
                </a>
              )}
            </div>
          )}

          {/* Opportunity-specific metadata badges (federal grant opportunities
              from Grants.gov — distinct from historical 990 grantmaking above). */}
          {resultType === 'grant_opportunity' && result.metadata && (
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              {result.metadata.opp_status && (
                <span
                  className={`px-2 py-1 rounded ${
                    result.metadata.is_open
                      ? 'bg-green-100 text-green-700'
                      : 'bg-gray-100 text-gray-700'
                  }`}
                >
                  {result.metadata.is_open ? '🟢' : '⚪'} {String(result.metadata.opp_status).charAt(0).toUpperCase() + String(result.metadata.opp_status).slice(1)}
                </span>
              )}
              {result.metadata.agency_name && (
                <span className="px-2 py-1 bg-rose-100 text-rose-700 rounded">
                  🏛️ {result.metadata.agency_name}
                </span>
              )}
              {result.metadata.opportunity_number && (
                <span className="px-2 py-1 bg-gray-100 text-gray-700 rounded">
                  #{result.metadata.opportunity_number}
                </span>
              )}
              {result.metadata.close_date && (
                <span className="px-2 py-1 bg-amber-100 text-amber-700 rounded">
                  📅 Closes {result.metadata.close_date}
                </span>
              )}
              {result.metadata.aln && (
                <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded">
                  ALN {result.metadata.aln}
                </span>
              )}
              {result.metadata.external_url && (
                <a
                  href={result.metadata.external_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="px-2 py-1 bg-gray-100 text-blue-600 hover:text-blue-800 hover:underline rounded inline-flex items-center gap-1"
                >
                  🔗 View on Grants.gov
                </a>
              )}
            </div>
          )}

          {/* Type badge (+ "Analysis pending" for unanalyzed meetings) */}
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${getTypeColor(resultType)}`}>
              {getTypeIcon(resultType)}
              {resultType.charAt(0).toUpperCase() + resultType.slice(1)}
            </span>
            {typeof result.metadata?.body_type_label === 'string' && result.metadata.body_type_label && (
              <span className="text-xs text-gray-500">{result.metadata.body_type_label}</span>
            )}
            {/* Muted amber pill: this meeting hasn't been AI-analyzed yet but is
                shown because its transcript is available. Mirrors the existing
                rounded-full px-2 py-1 text-xs badge style used across results. */}
            {isMeetingPending && (
              <span
                className="inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200"
                title="This meeting hasn't been analyzed yet — shown because its transcript is available."
              >
                <DocumentMagnifyingGlassIcon className="h-3.5 w-3.5" />
                Analysis pending
              </span>
            )}
          </div>
        </div>

        {/* Meeting-video still — decision/meeting results with a recording.
            Fixed-width 16:9 in the right rail of the row; rounded + clipped.
            Renders nothing when there's no recording (MeetingThumbnail → null),
            so non-recording results keep their current layout. */}
        {meetingVideoId && (
          <MeetingThumbnail
            videoId={meetingVideoId}
            alt={result.title}
            place={[
              (result.metadata?.jurisdiction as string | undefined) || '',
              (result.metadata?.state_code as string | undefined) || '',
            ].filter(Boolean).join(', ')}
            date={
              (result.metadata?.meeting_date ?? result.metadata?.date ?? result.metadata?.event_date) as
                | string
                | undefined
            }
            kind={inferThumbnailKind(result.title, resultType === 'decision' ? 'decision' : 'meeting')}
            className="hidden w-40 shrink-0 self-start rounded-md sm:block"
          />
        )}
      </div>
    </div>
    )
  }

  const stateLabel = selectedState ? (expandStateName(selectedState) || selectedState) : ''
  const Heading = section ? 'h2' : 'h1'

  return (
    <div className={section ? undefined : 'min-h-screen page-bg'}>
      <div className={section ? undefined : 'max-w-6xl mx-auto px-6 pb-6'}>
        {/* Search Header */}
        <div className={`bg-white rounded-lg shadow-sm mb-6 ${section ? 'p-4 sm:p-6' : 'p-6'}`}>
          {cameFromHome && (
            <button
              type="button"
              onClick={() => navigate('/')}
              className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-gray-600 transition-colors hover:text-gray-900"
            >
              <ArrowLeftIcon className="h-4 w-4" />
              Back to home
            </button>
          )}
          <Heading id={section ? 'search-heading' : undefined} className="mb-4 text-2xl font-bold text-gray-900 sm:text-3xl">
            {section ? `Search · ${place?.label ?? searchScopeLabel(selectedState, selectedCity)}` : 'Search local meetings, transcripts and votes'}
          </Heading>
          {place && (
            <p className="-mt-2 mb-3 text-sm text-gray-700" data-testid="search-town-note">
              Only records from {place.label}. State bills and national lists are left out.{' '}
              {place.city && stateLabel && (
                <button type="button" onClick={() => widen(selectedState)} className="font-semibold text-teal-800 underline">
                  Search all of {stateLabel}
                </button>
              )}
            </p>
          )}
          
          {/* Search bar and Filters share a row; on a phone Filters goes under it, so the box is wide enough to type in. */}
          <div className="flex flex-col items-stretch gap-3 sm:flex-row">
          <form onSubmit={handleSearch} role="search" className="relative min-w-0 flex-1" ref={searchContainerRef}>
            <div className="flex items-stretch gap-3">
            <div className="relative min-w-0 flex-1">
              <input
                ref={searchInputRef}
                type="text"
                aria-label="Search people, meetings, organizations, bills, topics, decisions and causes"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value)
                  setShowSuggestions(true)
                  setActiveSuggestionIdx(-1)
                }}
                onFocus={() => setShowSuggestions(true)}
                onKeyDown={handleSearchKeyDown}
                role="combobox"
                aria-expanded={showSuggestions && query.length >= 2}
                aria-autocomplete="list"
                aria-activedescendant={activeSuggestionIdx >= 0 ? `search-preview-opt-${activeSuggestionIdx}` : undefined}
                placeholder="A topic, name or place"
                className="w-full pl-4 pr-12 py-3 border-2 border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent text-lg text-gray-900"
              />

              {query && (
                <button
                  type="button"
                  onClick={() => {
                    setQuery('')
                    change({ q: null, tab: null })
                    searchInputRef.current?.focus()
                  }}
                  className="absolute right-4 top-3.5 text-gray-500 hover:text-gray-700"
                  aria-label="Clear search"
                >
                  <XMarkIcon className="h-6 w-6" aria-hidden="true" />
                </button>
              )}
            </div>
            <button
              type="submit"
              aria-label="Search"
              className="flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-primary-600 px-3.5 sm:px-5 text-white transition-colors hover:bg-primary-700"
            >
              <MagnifyingGlassIcon className="h-5 w-5" aria-hidden="true" />
              <span className="text-sm font-semibold sm:text-base">Search</span>
            </button>
            </div>

            {/* Rich Preview Dropdown with Grouped Results */}
            {showSuggestions && query.length >= 2 && (
              <div
                role="listbox"
                aria-label="Search suggestions"
                className="absolute z-10 w-full mt-2 bg-white border border-gray-200 rounded-lg shadow-xl max-h-96 overflow-y-auto"
              >
                {/* Clickable top row: Search all results for the typed query */}
                <button
                  id="search-preview-opt-0"
                  role="option"
                  aria-selected={activeSuggestionIdx === 0}
                  type="button"
                  onClick={() => {
                    setActiveSuggestionIdx(-1)
                    handleSearch()
                  }}
                  className={`w-full text-left px-4 py-2.5 border-b border-gray-200 flex items-center gap-2.5 text-sm font-medium transition-colors ${
                    activeSuggestionIdx === 0
                      ? 'bg-primary-50 text-primary-800'
                      : 'text-gray-900 hover:bg-gray-50'
                  }`}
                >
                  <MagnifyingGlassIcon className="h-4 w-4 text-primary-600 shrink-0" aria-hidden="true" />
                  <span className="truncate">
                    Search all results for &ldquo;{query.trim()}&rdquo;
                  </span>
                  <span className="ml-auto text-xs text-gray-500 shrink-0">Enter</span>
                </button>
                
                {/* Loading State */}
                {(isFetchingPreview || query !== debouncedQuery) && (
                  <div className="p-3">
                    <PanelSkeleton what="the search results" minHeight={120} />
                  </div>
                )}
                
                {/* Results */}
                {!isFetchingPreview && query === debouncedQuery && previewResults && previewResults.total_results > 0 && (
                  <>
                {/* Meetings Section */}
                {previewResults.results.meetings && previewResults.results.meetings.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <CalendarIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Meetings</span>
                      </div>
                      <button
                        onClick={() => handleViewAllCategory('meetings')}
                        className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                      >
                        View All
                      </button>
                    </div>
                    {previewResults.results.meetings.slice(0, 3).map((result, idx) => {
                      const navIdx = (previewSectionOffsets.meetings ?? 1) + idx
                      return (
                      <button
                        id={`search-preview-opt-${navIdx}`}
                        role="option"
                        aria-selected={activeSuggestionIdx === navIdx}
                        key={idx}
                        type="button"
                        onClick={() => openResult(result.url)}
                        className={`w-full text-left px-4 py-2 flex items-start gap-3 transition-colors ${
                          activeSuggestionIdx === navIdx ? 'bg-primary-50' : 'hover:bg-gray-50'
                        }`}
                      >
                        <CalendarIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                          {result.description && (
                            <div className="text-xs text-gray-500 line-clamp-2 mt-0.5">
                              {highlightSnippet(result.description)}
                            </div>
                          )}
                        </div>
                      </button>
                      )
                    })}
                  </div>
                )}

                {/* Decisions Section */}
                {previewResults.results.decisions && previewResults.results.decisions.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <ScaleIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Decisions</span>
                      </div>
                      <button
                        onClick={() => handleViewAllCategory('decisions')}
                        className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                      >
                        View All
                      </button>
                    </div>
                    {previewResults.results.decisions.slice(0, 3).map((result, idx) => {
                      const navIdx = (previewSectionOffsets.decisions ?? 1) + idx
                      return (
                      <button
                        id={`search-preview-opt-${navIdx}`}
                        role="option"
                        aria-selected={activeSuggestionIdx === navIdx}
                        key={idx}
                        type="button"
                        onClick={() => openResult(result.url)}
                        className={`w-full text-left px-4 py-2 flex items-start gap-3 transition-colors ${
                          activeSuggestionIdx === navIdx ? 'bg-primary-50' : 'hover:bg-gray-50'
                        }`}
                      >
                        <ScaleIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                      )
                    })}
                  </div>
                )}

                {/* Causes Section */}
                {previewResults.results.causes.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <HeartIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Causes</span>
                      </div>
                      {previewResults.results.causes.length > 0 && (
                        <button
                          onClick={() => handleViewAllCategory('causes')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                        >
                          View All
                        </button>
                      )}
                    </div>
                    {previewResults.results.causes.slice(0, 3).map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => openResult(result.url)}
                        className="w-full text-left px-4 py-2 hover:bg-gray-50 flex items-start gap-3 transition-colors"
                      >
                        <HeartIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {/* Leaders Section (government officials) */}
                {(previewResults.results.leaders ?? []).length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <UserIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Officials</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleViewAllCategory('leaders')}
                        className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                      >
                        View All
                      </button>
                    </div>
                    {(previewResults.results.leaders ?? []).slice(0, 3).map((result, idx) => {
                      const navIdx = (previewSectionOffsets.leaders ?? 1) + idx
                      return (
                      <button
                        id={`search-preview-opt-${navIdx}`}
                        role="option"
                        aria-selected={activeSuggestionIdx === navIdx}
                        key={idx}
                        type="button"
                        onClick={() => openResult(result.url)}
                        className={`w-full text-left px-4 py-2 flex items-start gap-3 transition-colors ${
                          activeSuggestionIdx === navIdx ? 'bg-primary-50' : 'hover:bg-gray-50'
                        }`}
                      >
                        {result.metadata?.photo_url ? (
                          <img
                            src={result.metadata.photo_url}
                            alt={result.title}
                            className="h-8 w-8 rounded-full object-cover flex-shrink-0 bg-gray-100 border border-gray-200"
                            onError={(e) => {
                              e.currentTarget.style.display = 'none'
                              const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                              if (fallback) fallback.style.display = 'flex'
                            }}
                          />
                        ) : null}
                        <span
                          className="h-8 w-8 rounded-full flex-shrink-0 items-center justify-center bg-gray-100 text-gray-600"
                          style={{ display: result.metadata?.photo_url ? 'none' : 'flex' }}
                          aria-hidden="true"
                        >
                          <UserIcon className="h-4 w-4" />
                        </span>
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">
                            {[result.metadata?.title, result.metadata?.jurisdiction]
                              .filter(Boolean)
                              .join(' – ') || result.subtitle}
                          </div>
                        </div>
                      </button>
                      )
                    })}
                  </div>
                )}

                {/* People Section (real people incl. residents/homeowners) */}
                {(previewResults.results.persons ?? []).length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <UserIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">People</span>
                      </div>
                      <button
                        onClick={() => handleViewAllCategory('persons')}
                        className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                      >
                        View All
                      </button>
                    </div>
                    {(previewResults.results.persons ?? []).slice(0, 3).map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => openResult(result.url)}
                        className="w-full text-left px-4 py-2 hover:bg-gray-50 flex items-start gap-3 transition-colors"
                      >
                        {result.metadata?.photo_url ? (
                          <img
                            src={result.metadata.photo_url}
                            alt={result.title}
                            className="h-8 w-8 rounded-full object-cover flex-shrink-0 bg-gray-100 border border-gray-200"
                            onError={(e) => {
                              e.currentTarget.style.display = 'none'
                              const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                              if (fallback) fallback.style.display = 'flex'
                            }}
                          />
                        ) : null}
                        <span
                          className="h-8 w-8 rounded-full flex-shrink-0 items-center justify-center bg-gray-100 text-gray-600"
                          style={{ display: result.metadata?.photo_url ? 'none' : 'flex' }}
                          aria-hidden="true"
                        >
                          <UserIcon className="h-4 w-4" />
                        </span>
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {/* Organizations Section */}
                {previewResults.results.organizations.length > 0 && (
                  <div>
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <BuildingOfficeIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Organizations</span>
                      </div>
                      {previewResults.results.organizations.length > 0 && (
                        <button
                          onClick={() => handleViewAllCategory('organizations')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                        >
                          View All
                        </button>
                      )}
                    </div>
                    {previewResults.results.organizations.slice(0, 3).map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => openResult(result.url)}
                        className="w-full text-left px-4 py-2 hover:bg-gray-50 flex items-start gap-3 transition-colors last:rounded-b-lg"
                      >
                        {/* Logo with fallback */}
                        {result.metadata?.logo_url ? (
                          <img 
                            src={result.metadata.logo_url} 
                            alt={result.title}
                            className="h-10 w-10 rounded object-contain flex-shrink-0 bg-gray-100 border border-gray-200"
                            onError={(e) => {
                              e.currentTarget.style.display = 'none'
                              const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                              if (fallback) fallback.style.display = 'flex'
                            }}
                          />
                        ) : null}
                        <div 
                          className="h-10 w-10 rounded flex items-center justify-center text-white text-sm font-bold flex-shrink-0"
                          style={{ 
                            backgroundColor: '#52796F',
                            display: result.metadata?.logo_url ? 'none' : 'flex'
                          }}
                        >
                          {result.title.charAt(0)}
                        </div>
                        
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {/* Bills Section */}
                {previewResults.results.bills && previewResults.results.bills.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <DocumentTextIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Bills</span>
                      </div>
                      {previewResults.results.bills.length > 0 && (
                        <button
                          onClick={() => handleViewAllCategory('bills')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                        >
                          View All
                        </button>
                      )}
                    </div>
                    {previewResults.results.bills.slice(0, 3).map((result, idx) => {
                      const navIdx = (previewSectionOffsets.bills ?? 1) + idx
                      return (
                      <button
                        id={`search-preview-opt-${navIdx}`}
                        role="option"
                        aria-selected={activeSuggestionIdx === navIdx}
                        key={idx}
                        type="button"
                        onClick={() => openResult(result.url)}
                        className={`w-full text-left px-4 py-2 flex items-start gap-3 transition-colors ${
                          activeSuggestionIdx === navIdx ? 'bg-primary-50' : 'hover:bg-gray-50'
                        }`}
                      >
                        <DocumentTextIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                      )
                    })}
                  </div>
                )}

                {/* Topics Section */}
                {previewResults.results.topics && previewResults.results.topics.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <ChatBubbleBottomCenterTextIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Topics</span>
                      </div>
                      {previewResults.results.topics.length > 0 && (
                        <button
                          onClick={() => handleViewAllCategory('topics')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                        >
                          View All
                        </button>
                      )}
                    </div>
                    {previewResults.results.topics.slice(0, 3).map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => openResult(result.url)}
                        className="w-full text-left px-4 py-2 hover:bg-gray-50 flex items-start gap-3 transition-colors"
                      >
                        <ChatBubbleBottomCenterTextIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {/* Questions Section (cross-jurisdiction policy questions) */}
                {previewResults.results.questions && previewResults.results.questions.length > 0 && (
                  <div className="border-b border-gray-200">
                    <div className="px-4 py-2 bg-gray-50 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <QuestionMarkCircleIcon className="h-4 w-4 text-gray-500" />
                        <span className="text-xs font-semibold text-gray-700">Questions</span>
                      </div>
                      <button
                        onClick={() => handleViewAllCategory('questions')}
                        className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                      >
                        View All
                      </button>
                    </div>
                    {previewResults.results.questions.slice(0, 3).map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => openResult(result.url)}
                        className="w-full text-left px-4 py-2 hover:bg-gray-50 flex items-start gap-3 transition-colors"
                      >
                        <QuestionMarkCircleIcon className="h-5 w-5 text-gray-600 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-gray-900 truncate">{result.title}</div>
                          <div className="text-sm text-gray-600 truncate">{result.subtitle}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}

                {/* Footer with total results */}
                <div className="px-4 py-2 bg-gray-50 text-center border-t border-gray-200">
                  <button
                    onClick={() => handleSearch()}
                    className="text-sm text-primary-600 hover:text-primary-700 font-medium"
                  >
                    See all results →
                  </button>
                </div>
                  </>
                )}
                
                {/* No Results State */}
                {!isFetchingPreview && query === debouncedQuery && previewResults && previewResults.total_results === 0 && (
                  <div className="px-4 py-8 text-center">
                    <p className="text-gray-600">No results found for "{query}"</p>
                    <p className="text-sm text-gray-500 mt-1">Try a different search term</p>
                  </div>
                )}
              </div>
            )}
          </form>

          {/* Keep Advanced Filters beside the search box. #4138: the header has no filters button of its own. */}
          <button
            onClick={() => setShowFilters(!showFilters)}
            aria-haspopup="dialog"
            aria-expanded={showFilters}
            className={`flex min-h-[44px] flex-shrink-0 items-center justify-center gap-2 px-3 sm:px-4 py-3 rounded-lg border-2 transition-colors text-sm ${
              showFilters
                ? 'border-primary-500 bg-primary-50 text-primary-700'
                : 'border-gray-300 text-gray-700 hover:border-gray-400 hover:bg-gray-50'
            }`}
          >
            <AdjustmentsHorizontalIcon className="h-4 w-4 sm:h-5 sm:w-5" />
            <span>Filters</span>
            {filterChips.length > 0 && (
              <span className="ml-1 px-2 py-0.5 bg-primary-600 text-white text-xs rounded-full">
                {filterChips.length}
              </span>
            )}
          </button>
          </div>

          <FilterChips chips={filterChips} onClearAll={clearNonPlaceFilters} />
          {dates && (
            <p className="mt-2 text-sm text-gray-700" data-testid="dates-note">
              Only meetings, decisions, documents, bills and news have dates, so other kinds of result are left out.
            </p>
          )}

          {/* Advanced Filters Flyout */}
          {showFilters && (
            <>
              {/* Backdrop */}
              <div 
                className="fixed inset-0 bg-black bg-opacity-50 z-[60]"
                onClick={() => setShowFilters(false)}
              />
              
              {/* Flyout Sidebar */}
              <div role="dialog" aria-labelledby="advanced-search-filters-title" className="fixed right-0 top-0 h-full w-full md:w-96 bg-white shadow-2xl z-[61] overflow-y-auto">
                <div className="p-6">
                  {/* Header */}
                  <div className="flex items-center justify-between mb-6">
                    <h3 id="advanced-search-filters-title" className="text-xl font-bold text-gray-900">Filters</h3>
                    <button
                      aria-label="Close search filters"
                      onClick={() => setShowFilters(false)}
                      className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-md transition-colors"
                    >
                      <XMarkIcon className="h-6 w-6" />
                    </button>
                  </div>

                  {/* Filters */}
                  <div className="space-y-6">
                {/* Result Types — replaces the old pill row. Pick which kinds of
                    results to include. */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="block text-sm font-medium text-gray-700">
                      Result types
                    </label>
                    <div className="flex items-center gap-3 text-xs">
                      <button
                        type="button"
                        onClick={() => changeTypes([...allowedTypes])}
                        className="text-primary-600 hover:text-primary-700 font-medium"
                      >
                        Select all
                      </button>
                      <button
                        type="button"
                        onClick={() => changeTypes([])}
                        className="text-gray-500 hover:text-gray-700 font-medium"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                  <div className="space-y-3">
                    {grouped(RESULT_TYPES.filter((t) => allowedTypes.includes(t.type)), (t) => t.type).map((group) => (
                      <div key={group.heading} className="space-y-1">
                        <p className="text-[11px] font-semibold text-gray-600">
                          {group.heading}
                        </p>
                        {group.items.map(({ type, label }) => {
                          const hasCountTotals = Boolean(tabCountsData?.type_totals)
                          const count = tabCountsData?.type_totals?.[type as keyof NonNullable<SearchResponse['type_totals']>]
                          return (
                            <label
                              key={type}
                              className="flex items-center gap-2 cursor-pointer group py-1"
                            >
                              <TickBox checked={pickedTypes.includes(type)} onToggle={() => toggleType(type)} />
                              <span className="text-gray-500 group-hover:text-gray-700">
                                {getTypeIcon(type)}
                              </span>
                              <span className="text-sm text-gray-700 group-hover:text-gray-900 flex-1 min-w-0 truncate">
                                {label}
                              </span>
                              {hasCountTotals && (
                                <span className="text-xs text-gray-500 tabular-nums shrink-0">
                                  {formatTabCount(count)}
                                </span>
                              )}
                            </label>
                          )
                        })}
                      </div>
                    ))}
                  </div>
                </div>

                {/* State Filter */}
                <div>
                  <label htmlFor="search-state-filter" className="block text-sm font-medium text-gray-700 mb-2">
                    State
                  </label>
                  <StateSelect
                    id="search-state-filter"
                    value={selectedState}
                    onChange={changeState}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                  />
                </div>

                {/* City (#5123): the city chip is gone, so the drawer names the city and widens it to the whole state in
                    one click (web_app/CLAUDE.md: broaden city → state → national in place). */}
                {selectedCity && (
                  <div data-testid="search-city-filter">
                    <p className="block text-sm font-medium text-gray-700 mb-2">City</p>
                    <div className="flex items-center justify-between gap-2 rounded-lg border border-gray-300 bg-white px-3 py-2">
                      <span className="min-w-0 truncate text-gray-900">{selectedCity}</span>
                      <button
                        type="button"
                        onClick={removeCity}
                        className="shrink-0 text-sm font-medium text-primary-700 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 rounded"
                      >
                        {selectedState ? `Search all of ${expandStateName(selectedState) || selectedState}` : 'Remove city'}
                      </button>
                    </div>
                  </div>
                )}

                {/* Body filter: appears once a state and city are chosen (#2823) */}
                <BodyFilterView
                  state={selectedState}
                  city={selectedCity}
                  bodies={placeBodies}
                  value={selectedBody}
                  onChange={changeBody}
                />

                <CountyBroadenView
                  target={countyTarget}
                  on={countyOn}
                  onChange={(on) => change({ county_fips: on && countyTarget ? countyTarget.fips : null, page: null, tab: null })}
                />

                <DateFilter
                  range={dates}
                  onChange={(next) => change({ date_from: next?.from ?? null, date_to: next?.to ?? null, tab: null })}
                />

                {/* Sort By */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Sort By
                  </label>
                  <select
                    value={sortBy}
                    onChange={(e) => changeSort(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                  >
                    <option value="relevance" className="text-gray-900">Relevance</option>
                    <optgroup label="Date">
                      <option value="date_desc" className="text-gray-900">Date (Newest first)</option>
                      <option value="date_asc" className="text-gray-900">Date (Oldest first)</option>
                    </optgroup>
                    <optgroup label="Decisions">
                      <option value="theme" className="text-gray-900">Theme (A-Z)</option>
                      <option value="outcome" className="text-gray-900">Outcome (A-Z)</option>
                    </optgroup>
                    <optgroup label="Organizations">
                      <option value="name-asc" className="text-gray-900">Name (A-Z)</option>
                      <option value="name-desc" className="text-gray-900">Name (Z-A)</option>
                      <option value="revenue-desc" className="text-gray-900">Revenue (High to Low)</option>
                      <option value="revenue-asc" className="text-gray-900">Revenue (Low to High)</option>
                      <option value="assets-desc" className="text-gray-900">Assets (High to Low)</option>
                      <option value="assets-asc" className="text-gray-900">Assets (Low to High)</option>
                    </optgroup>
                  </select>
                </div>

                {/* Organization type (#1221) — sub-types of the Organizations result
                    type, carried as ?org_type=. Counts are the API's real
                    org_type_totals for this query/place; blank when not counted. */}
                <fieldset disabled={!selectedTypes.includes('organizations')} className="disabled:opacity-50">
                  <legend className="block text-sm font-medium text-gray-700 mb-2">
                    Organization type
                  </legend>
                  <div className="space-y-1.5">
                    {ORG_SUBTYPES.map(({ id, label }) => {
                      const n = tabCountsData?.org_type_totals?.[id]
                      const showCount = Boolean(tabCountsData)
                      return (
                        <label key={id} className="flex items-center gap-2 cursor-pointer group py-1">
                          <TickBox checked={orgTypes.includes(id)} onToggle={() => toggleOrgType(id)} />
                          <span className="text-sm text-gray-700 group-hover:text-gray-900 flex-1">{label}</span>
                          {showCount && (
                            <span className="text-xs text-gray-500 tabular-nums">{formatTabCount(n)}</span>
                          )}
                        </label>
                      )
                    })}
                  </div>
                </fieldset>

                {/* NTEE category (for organizations) */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Nonprofit category (NTEE)
                  </label>
                  <select
                    value={nteeCategory}
                    onChange={(e) => change({ ntee: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                    disabled={!selectedTypes.includes('organizations')}
                  >
                    <option value="" className="text-gray-900">All Categories</option>
                    {Object.entries(NTEE_LABELS).map(([code, label]) => (
                      <option key={code} value={code} className="text-gray-900">{label}</option>
                    ))}
                  </select>
                </div>

                {/* Document type (for Meeting Documents). Narrows the official
                    meeting-document results to agendas, minutes, or attachments.
                    Gated on the 'meeting_documents' result type being selected. */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Document type
                  </label>
                  <select
                    value={selectedDocType}
                    onChange={(e) => change({ document_type: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                    disabled={!selectedTypes.includes('meeting_documents')}
                  >
                    <option value="" className="text-gray-900">All types</option>
                    <option value="agenda" className="text-gray-900">Agenda</option>
                    <option value="minutes" className="text-gray-900">Notes (minutes)</option>
                    <option value="attachment" className="text-gray-900">Attachments</option>
                  </select>
                  <p className="mt-1 text-xs text-gray-500">
                    Filters Meeting Documents by kind.
                  </p>
                </div>

                {/* Topic — named civic-topic catalog (/api/topics). Narrows
                    decisions / meetings / topics to the chosen topic's keyword set. */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Topic
                  </label>
                  <TopicTypeahead
                    topics={topicOptions ?? []}
                    selectedId={selectedTopicId}
                    onSelect={(id) => change({ topic_id: id })}
                  />
                  <p className="mt-1 text-xs text-gray-500">
                    Limits decisions, meetings &amp; topics to this civic topic.
                  </p>
                </div>

                {/* Cause — EveryOrg cause taxonomy. Narrows decisions/meetings/
                    topics to the cause's keyword set, matched through child
                    decisions then transcript content (cause -> decision -> meeting,
                    transcript fallback). ?cause_id= the slug. */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Cause
                  </label>
                  <select
                    value={selectedCauseId}
                    onChange={(e) => change({ cause_id: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                  >
                    <option value="" className="text-gray-900">All Causes</option>
                    {CAUSE_OPTIONS.map((c) => (
                      <option key={c.id} value={c.id} className="text-gray-900">
                        {c.label}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1 text-xs text-gray-500">
                    Limits decisions, meetings &amp; topics to this cause.
                  </p>
                </div>

                {/* Question — policy-question registry (/api/policy-question/).
                    Narrows decisions to those that instantiate the chosen question. */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Question
                  </label>
                  <select
                    value={selectedQuestionId}
                    onChange={(e) => change({ question_id: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                  >
                    <option value="" className="text-gray-900">All Questions</option>
                    {(questionOptions ?? []).map((qn) => (
                      <option key={qn.question_id} value={qn.question_id} className="text-gray-900">
                        {qn.canonical_text && qn.canonical_text.length > 80
                          ? `${qn.canonical_text.slice(0, 80)}…`
                          : (qn.canonical_text ?? qn.question_id)}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1 text-xs text-gray-500">
                    Limits decisions to those deciding this question.
                  </p>
                </div>
              </div>

                  {/* Full Text Search Checkbox */}
                  <div className="pt-4 border-t border-gray-200">
                    <label className="flex items-center gap-2 cursor-pointer group">
                      <TickBox checked={includeFullText} onToggle={() => change({ full_text: includeFullText ? null : 'true' })} />
                      <div className="flex-1">
                        <span className="text-sm font-medium text-gray-700 group-hover:text-gray-900 block">
                          Include full text
                        </span>
                        <span className="text-xs text-gray-500 block">
                          (bills, meeting transcripts & summaries)
                        </span>
                      </div>
                    </label>
                  </div>
                </div>

                {/* Footer Actions */}
                <div className="mt-8 pt-6 border-t border-gray-200 space-y-3">
                  <button
                    onClick={clearAllFilters}
                    className="w-full px-4 py-2.5 bg-gray-200 text-gray-700 rounded-md hover:bg-gray-300 transition-colors font-medium"
                  >
                    Clear all filters
                  </button>
                  <button
                    onClick={() => setShowFilters(false)}
                    className="w-full px-4 py-2.5 bg-primary-600 text-white rounded-md hover:bg-primary-700 transition-colors font-medium"
                  >
                    Show results
                  </button>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Before a search: what to try and what to browse. It comes before the
            place's own records, so a reader who arrives with only their town set isn't met by a long list. */}
        {!activeQuery && (otherChips.length === 0 || !searchEnabled) && !isLegTab && (
          <>
            {section ? (
              <SearchQuestions onPick={(words) => change({ q: words, tab: null })} />
            ) : (
              <>
              <SearchStart
                stateCode={selectedState || undefined}
                city={selectedCity || undefined}
                onTry={(words) => change({ q: words, tab: null })}
              />
              <SearchBrowse stateCode={selectedState || undefined} city={selectedCity || undefined} />
              </>
            )}
          </>
        )}

        {/* Search Results */}
        {/* Also always show when the Legislation browse tab is active (#2894). */}
        {!idle && (searchEnabled || isLegTab) && (
          <div>
            {(isSearching || isCountsLoading) && <PanelSkeleton what="the search results" minHeight={160} />}

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
                <p className="text-red-600">Error loading search results. Please try again.</p>
              </div>
            )}

            {/* No matches at all (counts came back empty). */}
            {nothingFound && (
              <NothingFound
                q={activeQuery}
                state={selectedState}
                city={selectedCity}
                chips={otherChips.filter((c) => c.key !== 'sort')}
                meetingsSearched={tabCountsData?.meetings_searched ?? searchResults?.meetings_searched}
                onWholeState={removeCity}
                onNationwide={() => changeState('')}
                onClearAll={clearAllFilters}
              />
            )}

            {/* #646: a link to the Places browser the person chooses (never a redirect). */}
            {!isCountsLoading && placesHandoff && (
              <PlacesHandoff mode={placesHandoff} q={activeQuery} state={selectedState} />
            )}

            {!nothingFound && searchResults && searchResults.total_results !== undefined && searchResults.pagination && (
              <>
                {/* Results Summary — headline is the ACTIVE tab's own count,
                    named for what it counts, never a sum across types, which
                    counts one meeting twice (#4567); the sub-line describes the
                    active tab's current page (pagination is per-tab). */}
                <div className="mb-6">
                  {tabCountsData && (
                  <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
                  <div>
                  <h2 className="text-xl font-semibold text-gray-900">
                    {isAll ? 'Results' : totalLabel(
                      countTotals?.[effectiveTab] ?? searchResults.total_results,
                      typeof countTotals?.[effectiveTab] !== 'number',
                      tabNoun(effectiveTab),
                    )}
                    {(() => {
                      const rawQ = (searchResults.query || activeQuery || '').trim()
                      if (!rawQ) return ''
                      return rawQ.startsWith('"') && rawQ.endsWith('"') ? ` for ${rawQ}` : ` for "${rawQ}"`
                    })()}
                  </h2>
                  <SpellingCorrection
                    correctedQuery={searchResults.corrected_query}
                    correctedFrom={searchResults.corrected_from}
                  />
                  </div>
                  {/* Visible sort (#1009): tailored to the active tab, synced with Filters panel. */}
                  {!isAll && (() => {
                    const tabSortOpts = sortOptionsForTab(effectiveTab)
                    const validSort = tabSortOpts.some((o) => o.value === sortBy) ? sortBy : 'relevance'
                    return (
                      <label className="inline-flex items-center gap-2 text-sm text-gray-700">
                        <span>Sort</span>
                        <select
                          value={validSort}
                          onChange={(e) => changeSort(e.target.value)}
                          className="rounded-lg border border-gray-300 bg-white px-2 py-1.5 text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500"
                          aria-label="Sort results"
                        >
                          {tabSortOpts.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </label>
                    )
                  })()}
                  </div>
                  )}
                  {!isAll && searchResults.total_results > 0 && (
                    <p className="text-sm text-gray-600 mt-1">
                      Showing {searchResults.pagination.offset + 1}–
                      {Math.min(searchResults.pagination.offset + searchResults.pagination.limit, searchResults.total_results)}
                      {' '}of {searchResults.total_results.toLocaleString()}{' '}
                      {listTab === 'meetings' && selectedBodyLabel
                        ? meetingsScopeLabel('Meetings', selectedBodyLabel)
                        : tabLabel(effectiveTab, RESULT_TABS.find((t) => t.key === effectiveTab)?.label ?? effectiveTab).toLowerCase()}
                      {selectedCity && selectedState
                        ? ` in ${selectedCity}, ${selectedState}`
                        : selectedState
                          ? ` in ${expandStateName(selectedState) || selectedState}`
                          : ''}
                    </p>
                  )}
                </div>

                {/* Jurisdiction Details Breakdown */}
                {jurisdictionDetails.length > 0 && (
                  <div className="mb-6 p-6 bg-gradient-to-br from-teal-50 to-blue-50 rounded-xl border border-teal-200">
                    <h3 className="text-lg font-semibold text-gray-900 mb-3 flex items-center gap-2">
                      <MapPinIcon className="h-6 w-6 text-teal-600" />
                      Your Jurisdictions
                    </h3>
                    <p className="text-sm text-gray-600 mb-4">
                      When you select a city, you're connected to {jurisdictionDetails.length} levels of government:
                    </p>
                    <div className="space-y-3">
                      {jurisdictionDetails.map((item, index) => {
                        const isExpanded = expandedJurisdictions.has(index)
                        return (
                          <div
                            key={index}
                            className="bg-white rounded-lg shadow-sm border border-gray-200 overflow-hidden transition-all duration-200 hover:shadow-md"
                          >
                            {/* Collapsed Header - Always Visible */}
                            <button
                              onClick={() => toggleJurisdictionExpansion(index)}
                              className="w-full flex items-center justify-between p-4 text-left hover:bg-gray-50 transition-colors"
                            >
                              <div className="flex-1">
                                <div className="flex items-center gap-2">
                                  <span className="font-semibold text-gray-900">{item.type}</span>
                                  <span className="text-gray-500">•</span>
                                  <span className="text-gray-700">{item.name}</span>
                                </div>
                                {!isExpanded && (
                                  <div className="text-sm text-gray-500 mt-1">
                                    Click to view details and discover data sources
                                  </div>
                                )}
                              </div>
                              <div className="flex items-center gap-3">
                                <CheckIcon className="h-5 w-5 text-green-600 flex-shrink-0" />
                                {isExpanded ? (
                                  <ChevronUpIcon className="h-5 w-5 text-gray-500 flex-shrink-0" />
                                ) : (
                                  <ChevronDownIcon className="h-5 w-5 text-gray-500 flex-shrink-0" />
                                )}
                              </div>
                            </button>

                            {/* Expanded Details */}
                            {isExpanded && (
                              <div className="px-4 pb-4 border-t border-gray-100 bg-gray-50">
                                <div className="mt-4 space-y-3">
                                  {/* Jurisdiction Info */}
                                  <div className="grid grid-cols-2 gap-4">
                                    <div>
                                      <div className="text-xs font-medium text-gray-500 mb-1">Type</div>
                                      <div className="text-sm text-gray-900">{item.type}</div>
                                    </div>
                                    <div>
                                      <div className="text-xs font-medium text-gray-500 mb-1">Name</div>
                                      <div className="text-sm text-gray-900">{item.name}</div>
                                    </div>
                                    {item.count !== undefined && (
                                      <div>
                                        <div className="text-xs font-medium text-gray-500 mb-1">Count</div>
                                        <div className="text-sm text-gray-900">{item.count.toLocaleString()}</div>
                                      </div>
                                    )}
                                  </div>

                                  {/* Discover Data Sources Button */}
                                  <div className="pt-3 border-t border-gray-200">
                                    <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                                      <div className="flex items-start gap-3">
                                        <div className="flex-shrink-0">
                                          <GlobeAltIcon className="h-5 w-5 text-blue-600" />
                                        </div>
                                        <div className="flex-1">
                                          <h4 className="text-sm font-semibold text-blue-900 mb-1">
                                            Automated Data Discovery
                                          </h4>
                                          <p className="text-xs text-blue-700 mb-3">
                                            Automatically find official websites, meeting agendas, YouTube channels, and social media for this jurisdiction.
                                          </p>
                                          <button
                                            onClick={(e) => {
                                              e.stopPropagation()
                                              // Navigate to discovery page
                                              const searchQuery = `${item.name} ${item.type}`
                                              navigate(`/discovery?q=${encodeURIComponent(searchQuery)}&jurisdiction=${encodeURIComponent(item.name ?? '')}`)
                                            }}
                                            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
                                          >
                                            <MagnifyingGlassIcon className="h-4 w-4" />
                                            Discover Data Sources
                                          </button>
                                        </div>
                                      </div>
                                    </div>
                                  </div>

                                  {/* What We'll Find */}
                                  <div className="pt-3 border-t border-gray-200">
                                    <div className="text-xs font-medium text-gray-500 mb-2">
                                      What We'll Discover
                                    </div>
                                    <div className="grid grid-cols-2 gap-2 text-sm">
                                      <div className="flex items-center gap-2 text-gray-700">
                                        <GlobeAltIcon className="h-4 w-4 text-gray-500" />
                                        Official Website
                                      </div>
                                      <div className="flex items-center gap-2 text-gray-700">
                                        <CalendarIcon className="h-4 w-4 text-gray-500" />
                                        Meeting Agendas
                                      </div>
                                      <div className="flex items-center gap-2 text-gray-700">
                                        <VideoCameraIcon className="h-4 w-4 text-gray-500" />
                                        YouTube Channels
                                      </div>
                                      <div className="flex items-center gap-2 text-gray-700">
                                        <BuildingOfficeIcon className="h-4 w-4 text-gray-500" />
                                        Social Media
                                      </div>
                                    </div>
                                  </div>
                                </div>
                              </div>
                            )}
                          </div>
                        )
                      })}
                    </div>
                    <div className="mt-4 p-4 bg-blue-100 rounded-lg">
                      <p className="text-sm text-blue-900">
                        <strong>💡 Why this matters:</strong> Each jurisdiction has its own meetings, budgets, and leaders that affect your daily life. Track all of them in one place.
                      </p>
                    </div>
                  </div>
                )}

                {/* Two-column results layout: a left filter sidebar (lg+) that
                    lists each content type with its real result count, and the
                    right column with the active type's results. On small screens
                    the sidebar is hidden and the horizontal tab bar is shown. */}
                {(() => {
                  const trimmed = activeQuery.trim()
                  const isUnquotedMultiWord =
                    trimmed.length > 0 &&
                    /\s+/.test(trimmed) &&
                    !(trimmed.startsWith('"') && trimmed.endsWith('"'))
                  const broadHits =
                    (tabCounts.meetings ?? 0) >= 500 || (tabCounts.documents ?? 0) >= 500
                  if (!isUnquotedMultiWord || !broadHits) return null
                  return (
                    <div
                      data-testid="exact-phrase-hint"
                      className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-teal-200 bg-teal-50/70 px-3.5 py-2 text-sm text-stone-700"
                    >
                      <span>
                        Showing records containing all words in any order. Broad meeting and transcript counts match each word separately.
                      </span>
                      <button
                        type="button"
                        onClick={() => change({ q: `"${trimmed}"`, page: '1' })}
                        className="shrink-0 rounded-full border border-teal-700 bg-white px-3 py-1 text-xs font-semibold text-teal-800 hover:bg-teal-100"
                      >
                        Search exact phrase &ldquo;{trimmed}&rdquo;
                      </button>
                    </div>
                  )
                })()}
                <div className="flex gap-6 lg:gap-8 items-start">
                  {/* Left filter sidebar — type list with counts (lg+ only).
                      Counts come straight from tabCounts (type_totals); no
                      fabricated numbers. */}
                  {availableTabs.length > 0 && (
                    <aside className="hidden lg:block w-60 shrink-0 lg:sticky lg:top-20">
                      <nav className="space-y-4" aria-label="Kinds of result">
                        {section && searchedKeys.length > 1 && (
                          <button
                            type="button"
                            onClick={() => selectTab(null)}
                            aria-current={isAll ? 'page' : undefined}
                            className={`flex w-full items-center rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                              isAll ? 'bg-primary-50 text-primary-700' : 'text-gray-600 hover:bg-gray-50'
                            }`}
                          >
                            All
                          </button>
                        )}
                        {grouped(availableTabs, (t) => t.key).map((group, groupIdx) => {
                          const showHeading = group.items.length > 1 || group.items[0].label !== group.heading
                          return (
                        <div
                          key={group.heading}
                          className={!showHeading && groupIdx > 0 ? 'border-t border-gray-200 pt-3' : undefined}
                        >
                        {showHeading && (
                          <h2 className="mb-1 px-3 text-xs font-semibold text-gray-600">{group.heading}</h2>
                        )}
                        {group.items.map(({ key, label }) => {
                          const isActive = listTab === key
                          const qTrimmed = activeQuery.trim()
                          const isBroadCount =
                            (key === 'meetings' || key === 'documents') &&
                            (tabCounts[key] ?? 0) >= 500 &&
                            qTrimmed.length > 0 &&
                            /\s+/.test(qTrimmed) &&
                            !(qTrimmed.startsWith('"') && qTrimmed.endsWith('"'))
                          return (
                            <button
                              key={key}
                              onClick={() => selectTab(key)}
                              aria-current={isActive ? 'page' : undefined}
                              className={`group flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                                isActive
                                  ? 'bg-primary-50 text-primary-700'
                                  : 'text-gray-600 hover:bg-gray-50'
                              }`}
                            >
                              <span className={isActive ? 'text-primary-600' : 'text-gray-500 group-hover:text-gray-500'}>
                                {getTypeIcon(key)}
                              </span>
                              <span className="min-w-0 leading-tight">
                                <span className="block">{tabLabel(key, label)}</span>
                                {isBroadCount && (
                                  <span data-testid="broad-count-note" className="block text-[11px] font-normal text-gray-500">
                                    Any word matched
                                  </span>
                                )}
                              </span>
                              {key in tabCounts && (
                                <span
                                  className={`ml-auto rounded-full px-2.5 py-1 text-sm font-bold ${
                                    isActive ? 'bg-primary-100 text-primary-700' : 'bg-gray-100 text-gray-600'
                                  }`}
                                >
                                  {formatTabCount(tabCounts[key])}
                                </span>
                              )}
                            </button>
                          )
                        })}
                        </div>
                          )
                        })}
                      </nav>
                    </aside>
                  )}

                  {/* Right column — active type's results + pagination. */}
                  <div className="min-w-0 flex-1">
                {/* Result-type Tabs — one per type that returned hits, Decisions
                    first. Shown below lg only; the sidebar replaces this on lg+. */}
                {availableTabs.length > 1 && (
                  <SearchResultTabsMobile
                    tabs={[...(section && searchedKeys.length > 1 ? [{ key: 'all', label: 'All' }] : []), ...grouped(availableTabs, (t) => t.key)
                      .flatMap((g) => g.items)]
                      .map(({ key, label }) => ({
                        key,
                        label: tabLabel(key, label),
                        icon: key === 'all' ? null : getTypeIcon(key),
                        count: key in tabCounts ? formatTabCount(tabCounts[key]) : undefined,
                      }))}
                    activeKey={isAll ? 'all' : effectiveTab}
                    onSelect={(key) => selectTab(key === 'all' ? null : key)}
                  />
                )}

                {/* Results by Type */}
                {isAll && (
                  <AllResults<SearchResult>
                    kinds={grouped(availableTabs, (t) => t.key)
                      .flatMap((g) => g.items)
                      .filter((t) => t.key !== 'legislation')
                      .map(({ key, label }) => ({ key, label: tabLabel(key, label), count: formatTabCount(tabCounts[key]) }))}
                    params={buildSearchParams()}
                    onSeeAll={selectTab}
                    renderRows={(key, rows) =>
                      key === 'decisions' || key === 'meetings' ? <StoryResultGrid results={rows} />
                      : key === 'documents' ? <TranscriptResultGrid results={rows} />
                      : key === 'news' ? <NewsResultGrid results={rows} />
                      : <div className="grid grid-cols-1 gap-4">{rows.map((result, idx) => <ResultCard key={idx} result={result} />)}</div>
                    }
                  />
                )}
                {listTab === 'leaders' &&
                  searchResults.results?.leaders &&
                  searchResults.results.leaders.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <UserIcon className="h-6 w-6 text-blue-600" />
                      Officials ({searchResults.type_totals?.leaders?.toLocaleString() || searchResults.results.leaders.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.leaders.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {listTab === 'persons' &&
                  searchResults.results?.persons &&
                  searchResults.results.persons.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <UserIcon className="h-6 w-6 text-sky-600" />
                      People ({searchResults.type_totals?.persons?.toLocaleString() || searchResults.results.persons.length})
                    </h3>
                    {(() => {
                      const persons = searchResults.results.persons
                      // Max revenue across the currently-rendered list, for bar widths.
                      const maxRevenue = persons.reduce((max, r) => {
                        const v = Number(r.metadata?.total_revenue)
                        return Number.isFinite(v) && v > max ? v : max
                      }, 0)
                      return (
                        <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
                          <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                              <tr>
                                <th className="px-4 py-3 w-12" />
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Leader</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Organization</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Cause</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Total Revenue</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Assets</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">Jurisdiction</th>
                                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500">File</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-200">
                              {persons.map((result, idx) => {
                                const m = result.metadata ?? {}
                                const revenue = Number(m.total_revenue)
                                const hasRevenue = Number.isFinite(revenue) && m.total_revenue != null
                                const assets = Number(m.total_assets)
                                const hasAssets = Number.isFinite(assets) && m.total_assets != null
                                const barWidth = hasRevenue && maxRevenue > 0
                                  ? Math.max(2, Math.round((revenue / maxRevenue) * 100))
                                  : 0
                                const cause = m.cause ?? null
                                const dotColor = cause
                                  ? causeDotColor(String(m.ntee_code ?? m.cause))
                                  : null
                                return (
                                  <tr key={idx} className="hover:bg-gray-50 transition-colors">
                                    {/* Avatar */}
                                    <td className="px-4 py-3">
                                      <div
                                        className="w-10 h-10 rounded-full flex items-center justify-center text-white text-base font-bold"
                                        style={{ backgroundColor: '#2F5D62' }}
                                      >
                                        {result.title?.charAt(0) ?? '?'}
                                      </div>
                                    </td>
                                    {/* Leader */}
                                    <td className="px-4 py-3 align-top">
                                      <div
                                        onClick={() => openResult(result.url)}
                                        className={`font-semibold text-gray-900 ${
                                          result.url ? 'cursor-pointer hover:text-blue-600' : ''
                                        }`}
                                      >
                                        {result.title}
                                      </div>
                                      <div className="text-xs text-gray-500 mt-0.5">
                                        {m.title ?? 'Leader'}
                                      </div>
                                    </td>
                                    {/* Organization */}
                                    <td className="px-4 py-3 align-top">
                                      <div className="text-sm text-gray-900">{m.organization ?? '—'}</div>
                                      {m.ein && (
                                        <div className="text-xs text-gray-500 mt-0.5">EIN {formatEin(String(m.ein))}</div>
                                      )}
                                    </td>
                                    {/* Cause */}
                                    <td className="px-4 py-3 align-top">
                                      {cause ? (
                                        <div className="flex items-center gap-2">
                                          <span
                                            className="inline-block w-2.5 h-2.5 rounded-full flex-shrink-0"
                                            style={{ backgroundColor: dotColor ?? '#9CA3AF' }}
                                          />
                                          <span className="text-sm text-gray-700">{cause}</span>
                                        </div>
                                      ) : null}
                                    </td>
                                    {/* Total Revenue */}
                                    <td className="px-4 py-3 align-top">
                                      {hasRevenue ? (
                                        <div className="flex items-center gap-2 min-w-[120px]">
                                          <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                                            <div
                                              className="h-full bg-sky-500 rounded-full"
                                              style={{ width: `${barWidth}%` }}
                                            />
                                          </div>
                                          <span className="text-xs text-gray-700 whitespace-nowrap">
                                            {formatCurrency(revenue)}
                                          </span>
                                        </div>
                                      ) : null}
                                    </td>
                                    {/* Assets */}
                                    <td className="px-4 py-3 align-top text-sm text-gray-700 whitespace-nowrap">
                                      {hasAssets ? formatCurrency(assets) : null}
                                    </td>
                                    {/* Jurisdiction */}
                                    <td className="px-4 py-3 align-top">
                                      {m.city && <div className="text-sm text-gray-900">{titleCaseCity(m.city)}</div>}
                                      {m.state && <div className="text-xs text-gray-500 mt-0.5">{expandStateName(m.state)}</div>}
                                    </td>
                                    {/* File */}
                                    <td className="px-4 py-3 align-top">
                                      {m.filing_url ? (
                                        <a
                                          href={m.filing_url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="text-gray-500 hover:text-blue-600"
                                          title="View 990 filing"
                                        >
                                          <DocumentTextIcon className="h-5 w-5" />
                                        </a>
                                      ) : null}
                                    </td>
                                  </tr>
                                )
                              })}
                            </tbody>
                          </table>
                        </div>
                      )
                    })()}
                  </div>
                )}

                {listTab === 'meetings' && searchResults.results?.meetings && searchResults.results.meetings.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <CalendarIcon className="h-6 w-6 text-green-600" />
                      Meetings ({searchResults.type_totals?.meetings?.toLocaleString() || searchResults.results.meetings.length})
                    </h3>
                    <StoryResultGrid results={searchResults.results.meetings} />
                  </div>
                )}

                {listTab === 'documents' && searchResults.results?.documents && searchResults.results.documents.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <DocumentMagnifyingGlassIcon className="h-6 w-6 text-cyan-600" />
                      Transcript passages ({searchResults.type_totals?.documents?.toLocaleString() || searchResults.results.documents.length})
                    </h3>
                    <p className="text-sm text-gray-500 mb-4 -mt-2">
                      Passages from meeting transcripts that mention your search term — the discussion itself, even when it never became a titled agenda item or a recorded decision.
                    </p>
                    <TranscriptResultGrid results={searchResults.results.documents} />
                  </div>
                )}

                {listTab === 'meeting_documents' && searchResults.results?.meeting_documents && searchResults.results.meeting_documents.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <DocumentTextIcon className="h-6 w-6 text-cyan-600" />
                      Meeting Documents ({searchResults.type_totals?.meeting_documents?.toLocaleString() || searchResults.results.meeting_documents.length})
                    </h3>
                    <p className="text-sm text-gray-500 mb-4 -mt-2">
                      Official meeting PDFs — agendas, notes (minutes), and attachments. Click any document to open it in the PDF viewer.
                    </p>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.meeting_documents.map((result, idx) => {
                        const md = (result.metadata ?? {}) as Record<string, any>
                        // PDF link: prefer the explicit metadata.document_url, fall
                        // back to result.url (both are the same direct PDF link).
                        const pdfUrl = (md.document_url as string) || result.url || ''
                        // Type badge label from metadata.document_type.
                        const dt = String(md.document_type ?? '').toLowerCase()
                        const badgeLabel =
                          dt === 'minutes' ? 'Notes'
                          : dt === 'attachment' ? 'Attachment'
                          : dt === 'agenda' ? 'Agenda'
                          : (md.document_type as string) || 'Document'
                        const badgeColor =
                          dt === 'minutes' ? 'bg-amber-100 text-amber-700 border-amber-200'
                          : dt === 'attachment' ? 'bg-gray-100 text-gray-700 border-gray-200'
                          : 'bg-cyan-100 text-cyan-700 border-cyan-200'
                        return (
                          <div
                            key={result.url || idx}
                            className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow"
                          >
                            <div className="flex items-start gap-3">
                              <div className="p-2 rounded-lg border bg-cyan-100 text-cyan-700 border-cyan-200">
                                <DocumentTextIcon className="h-5 w-5" />
                              </div>
                              <div className="flex-1 min-w-0">
                                <div className="flex items-center flex-wrap gap-2 mb-1">
                                  <span className={`px-2 py-0.5 rounded text-xs font-medium border ${badgeColor}`}>
                                    {badgeLabel}
                                  </span>
                                  {md.body_name && (
                                    <span className="text-xs text-gray-500">{md.body_name}</span>
                                  )}
                                </div>
                                {pdfUrl ? (
                                  docViewer ? (
                                    <button
                                      type="button"
                                      onClick={() =>
                                        docViewer.openDocument({
                                          url: pdfUrl,
                                          label: result.title,
                                          caption: [badgeLabel, md.body_name, md.date]
                                            .filter(Boolean)
                                            .join(' • '),
                                          // Orphan docs have no matched meeting to link back to.
                                          backHref: md.meeting_id
                                            ? `/meetings/${encodeURIComponent(String(md.meeting_id))}`
                                            : undefined,
                                        })
                                      }
                                      className="font-semibold text-gray-900 mb-1 inline-flex items-center gap-1 cursor-pointer text-left hover:text-blue-600"
                                    >
                                      {result.title}
                                      <span aria-hidden="true" className="text-xs text-gray-500">⤢</span>
                                    </button>
                                  ) : (
                                    <a
                                      href={pdfUrl}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="font-semibold text-gray-900 mb-1 inline-flex items-center gap-1 cursor-pointer hover:text-blue-600"
                                    >
                                      {result.title}
                                      <span aria-hidden="true" className="text-xs text-gray-500">↗</span>
                                    </a>
                                  )
                                ) : (
                                  <h4 className="font-semibold text-gray-900 mb-1">{result.title}</h4>
                                )}
                                {result.subtitle && (
                                  <p className="text-sm text-gray-600 mb-1">{result.subtitle}</p>
                                )}
                                <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-gray-500 mb-2">
                                  {md.date && <span>{md.date}</span>}
                                  {md.jurisdiction && <span>{md.jurisdiction}</span>}
                                </div>
                                {/* ts_headline snippet: matched passage wrapped in
                                    literal <mark>…</mark> markers. Reuse the shared
                                    highlightSnippet helper so segments are React-
                                    escaped (no dangerouslySetInnerHTML). */}
                                {result.description && (
                                  <p className="text-sm text-gray-500 line-clamp-3">
                                    {highlightSnippet(result.description)}
                                  </p>
                                )}
                              </div>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                )}

                {listTab === 'organizations' && searchResults.results?.organizations && searchResults.results.organizations.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <BuildingOfficeIcon className="h-6 w-6 text-purple-600" />
                      Organizations ({searchResults.type_totals?.organizations?.toLocaleString() || searchResults.results.organizations.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.organizations.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {listTab === 'causes' && searchResults.results?.causes && searchResults.results.causes.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <HeartIcon className="h-6 w-6 text-pink-600" />
                      Causes ({searchResults.type_totals?.causes?.toLocaleString() || searchResults.results.causes.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.causes.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {listTab === 'bills' && searchResults.results?.bills && searchResults.results.bills.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <DocumentTextIcon className="h-6 w-6 text-indigo-600" />
                      Bills ({searchResults.type_totals?.bills?.toLocaleString() || searchResults.results.bills.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.bills.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {/* Legislation browse tab (#2894) — uses /api/legislation, not the
                    keyword-search API.  Shows Type + Subtype dropdowns and a card
                    list of matching items.  Always visible when tab=legislation. */}
                {listTab === 'legislation' && (
                  <div className="mb-8">
                    {/* Type / Subtype filter row */}
                    <div className="flex flex-wrap gap-3 mb-5">
                      {/* Type select */}
                      <div className="flex flex-col gap-1 min-w-[180px]">
                        <label htmlFor="leg-type" className="text-xs font-semibold text-gray-500 tracking-wide">
                          Type
                        </label>
                        <select
                          id="leg-type"
                          value={legType}
                          onChange={(e) => setLegType(e.target.value)}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm text-gray-900 bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
                        >
                          <option value="">All types</option>
                          {(legFacets?.types ?? []).map((t) => (
                            <option key={t.item_type} value={t.item_type}>
                              {t.label} ({t.count.toLocaleString()})
                            </option>
                          ))}
                        </select>
                      </div>

                      {/* Subtype select — only shown when a type is selected and has subtypes */}
                      {legType && (legFacets?.types.find((t) => t.item_type === legType)?.subtypes.length ?? 0) > 1 && (
                        <div className="flex flex-col gap-1 min-w-[200px]">
                          <label htmlFor="leg-subtype" className="text-xs font-semibold text-gray-500 tracking-wide">
                            Subtype
                          </label>
                          <select
                            id="leg-subtype"
                            value={legSubtype}
                            onChange={(e) => setLegSubtype(e.target.value)}
                            className="px-3 py-2 border border-gray-300 rounded-lg text-sm text-gray-900 bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
                          >
                            <option value="">All subtypes</option>
                            {(legFacets?.types.find((t) => t.item_type === legType)?.subtypes ?? []).map((s) => (
                              <option key={s.item_subtype} value={s.item_subtype}>
                                {s.label} ({s.count.toLocaleString()})
                              </option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>

                    {/* Scope label */}
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <ScaleIcon className="h-6 w-6 text-indigo-600" />
                      {tabLabel('legislation', 'Local laws')}
                      {legResults && (
                        <span className="ml-auto text-sm font-normal text-gray-500">
                          {legResults.total.toLocaleString()} item{legResults.total !== 1 ? 's' : ''}
                        </span>
                      )}
                    </h3>

                    {isLegLoading && (
                      <div className="text-sm text-gray-500 py-8 text-center">Loading legislation…</div>
                    )}

                    {!isLegLoading && legResults && legResults.items.length === 0 && (
                      <div className="text-sm text-gray-500 py-8 text-center">No legislation found for this filter.</div>
                    )}

                    {!isLegLoading && legResults && legResults.items.length > 0 && (
                      <div className="grid grid-cols-1 gap-3">
                        {legResults.items.map((item: LegislationItem) => (
                          <LegislationCard key={item.legislative_item_id} item={item} />
                        ))}
                      </div>
                    )}

                    {/* Pagination for legislation results */}
                    {legResults && legResults.total > 20 && (
                      <div className="mt-6 flex items-center justify-between">
                        <button
                          disabled={currentPage <= 1}
                          onClick={() => handlePageChange(currentPage - 1)}
                          className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg disabled:opacity-40 hover:bg-gray-50"
                        >
                          Previous
                        </button>
                        <span className="text-sm text-gray-600">
                          Page {currentPage} of {Math.ceil(legResults.total / 20).toLocaleString()}
                        </span>
                        <button
                          disabled={currentPage >= Math.ceil(legResults.total / 20)}
                          onClick={() => handlePageChange(currentPage + 1)}
                          className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg disabled:opacity-40 hover:bg-gray-50"
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {listTab === 'topics' && searchResults.results?.topics && searchResults.results.topics.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <ChatBubbleBottomCenterTextIcon className="h-6 w-6 text-teal-600" />
                      Topics ({searchResults.type_totals?.topics?.toLocaleString() || searchResults.results.topics.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.topics.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {/* Questions — cross-jurisdiction policy questions. Generic
                    ResultCard handles the title/subtitle/description; result.url
                    routes to /policy-question/{id} via openResult(). */}
                {listTab === 'questions' && searchResults.results?.questions && searchResults.results.questions.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <QuestionMarkCircleIcon className="h-6 w-6 text-violet-600" />
                      Questions ({searchResults.type_totals?.questions?.toLocaleString() || searchResults.results.questions.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.questions.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {listTab === 'decisions' && searchResults.results?.decisions && searchResults.results.decisions.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <ScaleIcon className="h-6 w-6 text-amber-600" />
                      Decisions ({searchResults.type_totals?.decisions?.toLocaleString() || searchResults.results.decisions.length})
                    </h3>
                    <StoryResultGrid results={searchResults.results.decisions} />
                  </div>
                )}

                {listTab === 'jurisdictions' && searchResults.results?.jurisdictions && searchResults.results.jurisdictions.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <MapPinIcon className="h-6 w-6 text-orange-600" />
                      Jurisdictions ({searchResults.type_totals?.jurisdictions?.toLocaleString() || searchResults.results.jurisdictions.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.jurisdictions.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {listTab === 'grants' && searchResults.results?.grants && searchResults.results.grants.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <BanknotesIcon className="h-6 w-6 text-emerald-600" />
                      Grants ({searchResults.type_totals?.grants?.toLocaleString() || searchResults.results.grants.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.grants.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {/* Grant Opportunities — open federal funding (Grants.gov).
                    Distinct from historical 990 grantmaking ("Grants") above. */}
                {listTab === 'grant_opportunities' && searchResults.results?.grant_opportunities && searchResults.results.grant_opportunities.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <MegaphoneIcon className="h-6 w-6 text-rose-600" />
                      Grant Opportunities ({searchResults.type_totals?.grant_opportunities?.toLocaleString() || searchResults.results.grant_opportunities.length})
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.grant_opportunities.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {/* News — local-government headlines (public.news_story), scoped by the same state/city filter. */}
                {listTab === 'news' && searchResults.results?.news && searchResults.results.news.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <NewspaperIcon className="h-6 w-6 text-red-600" />
                      News ({searchResults.type_totals?.news?.toLocaleString() || searchResults.results.news.length})
                      {searchResults.filters?.city ? ` · ${searchResults.filters.city}` : searchResults.filters?.state ? ` · ${searchResults.filters.state}` : ' · National'}
                    </h3>
                    <p className="text-sm text-gray-500 mb-4 -mt-2">
                      Headlines from local reporting on government meetings and decisions. Each links to the publisher.
                    </p>
                    <NewsResultGrid results={searchResults.results.news} />
                  </div>
                )}

                {/* Newsletters: past Our Town Weekly editions, each linking to its week (#4415). */}
                {listTab === 'newsletters' && searchResults.results?.newsletters && searchResults.results.newsletters.length > 0 && (
                  <div className="mb-8">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                      <EnvelopeIcon className="h-6 w-6 text-lime-700" />
                      Newsletters ({searchResults.type_totals?.newsletters?.toLocaleString() || searchResults.results.newsletters.length})
                    </h3>
                    <p className="text-sm text-gray-500 mb-4 -mt-2">
                      Past editions of Our Town Weekly. Each opens that week's paper, with the matching lines shown here.
                    </p>
                    <div className="grid grid-cols-1 gap-4">
                      {searchResults.results.newsletters.map((result, idx) => (
                        <ResultCard key={idx} result={result} />
                      ))}
                    </div>
                  </div>
                )}

                {/* #4330: this type isn't available on this site yet. Say so; never show 0 results. */}
                {!isAll && resultListState(searchResults, effectiveTab) === 'unserved' && (
                  <div className="text-center py-12 bg-white rounded-lg border border-gray-200" role="status">
                    <h3 className="text-lg font-semibold text-gray-900 mb-2">Not available on this site yet</h3>
                    <p className="text-gray-600">{unservedTabMessage(effectiveTab)}</p>
                  </div>
                )}

                {/* #4162: the list timed out. Say so and offer to try again; never "no results". */}
                {!isAll && resultListState(searchResults, effectiveTab) === 'timed_out' && (
                  <div className="text-center py-12 bg-white rounded-lg border border-gray-200" role="status">
                    <h3 className="text-lg font-semibold text-gray-900 mb-2">This search took too long</h3>
                    <p className="text-gray-600 mb-4">
                      The results didn't come back in time. They may be there; try again.
                    </p>
                    <button
                      type="button"
                      onClick={() => { void refetchResults() }}
                      disabled={isRefetchingResults}
                      className="rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 disabled:opacity-60"
                    >
                      {isRefetchingResults ? 'Trying again…' : 'Try again'}
                    </button>
                  </div>
                )}

                {/* No Results — never show when the active tab already returned rows (e.g. uncounted Grants). */}
                {!isLegTab && !isAll &&
                  resultListState(searchResults, effectiveTab) === 'empty' &&
                  ((searchResults.results[effectiveTab as keyof SearchResponse['results']] ?? []) as SearchResult[]).length === 0 && (
                  <div className="text-center py-12 bg-white rounded-lg border border-gray-200">
                    <MagnifyingGlassIcon className="h-16 w-16 text-gray-300 mx-auto mb-4" />
                    <h3 className="text-lg font-semibold text-gray-900 mb-2">No results found</h3>
                    <p className="text-gray-600">
                      Try different keywords or adjust your filters
                    </p>
                  </div>
                )}

                {/* Pagination Controls */}
                {!isAll && searchResults.total_results > 0 && searchResults.pagination.total_pages > 1 && (
                  <div className="mt-8 flex flex-col items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white p-4 sm:flex-row">
                    <div className="text-sm text-gray-600">
                      Page {searchResults.pagination.page} of {searchResults.pagination.total_pages}
                      <span className="ml-2">•</span>
                      <span className="ml-2">{searchResults.total_results} total results</span>
                    </div>
                    
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handlePageChange(searchResults.pagination.page - 1)}
                        disabled={!searchResults.pagination.has_prev}
                        className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                          searchResults.pagination.has_prev
                            ? 'bg-primary-600 text-white hover:bg-primary-700'
                            : 'bg-gray-100 text-gray-600 cursor-not-allowed'
                        }`}
                      >
                        ← Previous
                      </button>
                      
                      {/* Page numbers; a phone has room for Previous and Next only. */}
                      <div className="hidden items-center gap-1 sm:flex">
                        {Array.from({ length: Math.min(5, searchResults.pagination.total_pages) }, (_, i) => {
                          const pageNum = Math.max(
                            1,
                            Math.min(
                              searchResults.pagination.page - 2 + i,
                              searchResults.pagination.total_pages - 4
                            )
                          ) + Math.min(i, 4)
                          
                          if (pageNum > searchResults.pagination.total_pages) return null
                          
                          return (
                            <button
                              key={pageNum}
                              onClick={() => handlePageChange(pageNum)}
                              aria-label={`Page ${pageNum}`}
                              aria-current={pageNum === searchResults.pagination.page ? 'page' : undefined}
                              className={`px-3 py-1 rounded ${
                                pageNum === searchResults.pagination.page
                                  ? 'bg-primary-600 text-white font-semibold'
                                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                              }`}
                            >
                              {pageNum}
                            </button>
                          )
                        })}
                      </div>
                      
                      <button
                        onClick={() => handlePageChange(searchResults.pagination.page + 1)}
                        disabled={!searchResults.pagination.has_next}
                        className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                          searchResults.pagination.has_next
                            ? 'bg-primary-600 text-white hover:bg-primary-700'
                            : 'bg-gray-100 text-gray-600 cursor-not-allowed'
                        }`}
                      >
                        Next →
                      </button>
                    </div>
                  </div>
                )}
                  </div>{/* /right column */}
                </div>{/* /two-column results layout */}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

export default function UnifiedSearch({ section }: { section?: EmbeddedSearch } = {}) {
  return (
    <DocumentViewerProvider>
      <UnifiedSearchInner section={section} />
    </DocumentViewerProvider>
  )
}

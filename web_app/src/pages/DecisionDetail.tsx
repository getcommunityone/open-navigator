import { useState } from 'react'
import { BillsMentioned } from '../components/bills/MeetingBillLinks'
import { useParams, useNavigate, useLocation, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import MeetingPlayer from '../components/MeetingPlayer'
import { DocumentViewerProvider, useDocumentViewer } from '../components/DocumentViewerContext'
import { MeetingVideoProvider, EvidenceLink, RecordingTextLink, WatchRecordingLink } from '../components/MeetingVideoContext'
import {
  ArrowLeftIcon,
  MapPinIcon,
  ChartBarIcon,
  SparklesIcon,
  UsersIcon,
  CalendarIcon,
  FilmIcon,
  DocumentTextIcon,
  DocumentIcon,
  BuildingOffice2Icon,
} from '@heroicons/react/24/outline'
import DecisionPublicComment from '../components/DecisionPublicComment'
import { ProvenancePanel, type Provenance } from '../components/AnalysisProvenance'
import RecordActions from '../components/actions/RecordActions'
import ReportMistake from '../components/ReportMistake'
import { withSpan } from '../instrumentation'
import PageSkeleton from '../components/loading/PageSkeleton'
import { expandStateName } from '../utils/formatters'
import { type Speaker, parseSpeaker } from '../lib/speakers'
import { formatDateOnly } from '../lib/dates'
import { viewKicker, viewPrevailed, viewsEyebrow } from '../utils/decisionViews'
import NeutralLineNote from '../components/NeutralLineNote'

// Agenda / minutes (and any future) document attached to the meeting. `url` is an
// absolute external PDF link that opens in a new tab. `body_name` is a terse
// source key (e.g. "projects") — not shown on the chip labels.
interface DecisionDocument {
  document_type: 'agenda' | 'minutes' | string
  url: string
  doc_date?: string | null
  body_name?: string | null
}

// Parsed official agenda/minutes content (public.meeting_document) for the
// decision's meeting — distinct from the document LINK chips (DecisionDocument).
interface AgendaItem { item_number?: string | null; title?: string | null; disposition?: string | null }
interface Motion { on_item?: string | null; moved_by?: string | null; seconded_by?: string | null; text?: string | null }
interface RecordedVote { on_item?: string | null; yes?: number | null; no?: number | null; abstain?: number | null; result?: string | null }
interface MeetingRecordEntry {
  doc_kind: 'agenda' | 'minutes' | string
  meeting_body?: string | null
  agenda_items?: AgendaItem[] | null
  motions?: Motion[] | null
  recorded_votes?: RecordedVote[] | null
  continuances?: { item?: string | null; continued_to?: string | null }[] | null
  legislation_numbers?: string[] | null
  source_urls?: string[] | null
}

interface DecisionDetail {
  event_decision_id: string
  headline?: string | null
  decision_statement?: string | null
  outcome?: string | null
  primary_theme?: string | null
  vote_tally?: Record<string, number> | null
  human_element?: unknown
  competing_views?: unknown
  smart_brevity?: unknown
  legislation_refs?: unknown
  financial_item_refs?: unknown
  place_refs?: unknown
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  state?: string | null
  state_code?: string | null
  city?: string | null
  c1_event_id?: string | null
  meeting_name?: string | null
  meeting_date?: string | null
  meeting_video_id?: string | null
  /** Meeting type label; null/absent when blank or UNKNOWN (#797). */
  meeting_type?: string | null
  source_ai_model?: string | null
  extracted_at?: string | null
  /** How this summary was made (#798); null when nothing was recorded. */
  provenance?: Provenance | null
  // Phase 3: agenda/minutes document links (served by GET /api/decision/{id}).
  documents?: DecisionDocument[] | null
  has_agenda?: boolean | null
  has_minutes?: boolean | null
  minutes_status?: 'published' | 'not_published' | null
  // Estimated minutes publish date: present ONLY when minutes are unpublished AND
  // a reliable estimate exists (median publish lag for this jurisdiction); else null.
  expected_minutes_date?: string | null // ISO 'YYYY-MM-DD'
  minutes_typical_lag_days?: number | null // median publish lag used (e.g. 1)
  minutes_lag_sample_n?: number | null // sample size behind the estimate (e.g. 227)
  // Parsed official agenda/minutes content for the meeting (agenda items, motions,
  // recorded votes) — empty/absent when no document was enriched for this meeting.
  meeting_record?: MeetingRecordEntry[] | null
}

// snake_case / camelCase JSON key -> human label
function humanizeKey(key: string): string {
  return key
    .replace(/_/g, ' ')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

function isEmpty(value: unknown): boolean {
  if (value === null || value === undefined || value === '') return true
  if (Array.isArray(value)) return value.length === 0
  if (typeof value === 'object') return Object.keys(value as object).length === 0
  return false
}

// Stable reading order for the AI JSONB payloads. Postgres returns JSONB keys in
// storage order, not schema order, so without this `one_big_thing` can render
// after `whats_next`. Known keys sort by this list; unknown keys keep their
// original order, appended after.
const KEY_ORDER = [
  // smart_brevity
  'one_big_thing',
  'why_it_matters',
  'by_the_numbers',
  'big_picture',
  'for_it_summary',
  'against_it_summary',
  'whats_next',
  // competing_views
  'dominant_view',
  'counter_views',
  'view_label',
  'problem_diagnosis',
  'causal_story',
  'proposed_remedy',
  // human_element
  'emotional_tone',
  'supporters',
  'opponents',
  'personal_stories',
  'humor_and_light_moments',
  'intensity',
  'primary_emotions',
  'plain_summary',
  'story_headline',
  'story_detail',
  'why_it_mattered_to_the_decision',
  'speaker_id',
  'summary',
  'tone',
]

function orderedEntries(obj: Record<string, unknown>): [string, unknown][] {
  const rank = (k: string) => {
    const i = KEY_ORDER.indexOf(k)
    return i === -1 ? KEY_ORDER.length : i
  }
  return Object.entries(obj)
    .filter(([, v]) => !isEmpty(v))
    .map((entry, idx) => [entry, idx] as const)
    .sort(([a, ai], [b, bi]) => rank(a[0]) - rank(b[0]) || ai - bi)
    .map(([entry]) => entry)
}

// Generic, defensive renderer: the AI JSONB payloads vary in shape, so render
// strings as paragraphs, numbers/booleans inline, arrays as lists, and objects
// as labeled nested sections — never crash on an unexpected structure.
function JsonValue({ value, depth = 0 }: { value: unknown; depth?: number }) {
  if (isEmpty(value)) return null

  if (typeof value === 'string') {
    return <p className="text-sm text-gray-700 whitespace-pre-line">{value}</p>
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return <span className="text-sm text-gray-900 font-medium">{String(value)}</span>
  }
  if (Array.isArray(value)) {
    return (
      <ul className="list-disc list-inside space-y-1">
        {value.map((item, idx) => (
          <li key={idx} className="text-sm text-gray-700">
            <JsonValue value={item} depth={depth + 1} />
          </li>
        ))}
      </ul>
    )
  }
  // object
  return (
    <div className={depth > 0 ? 'space-y-2 pl-3 border-l border-gray-100' : 'space-y-3'}>
      {orderedEntries(value as Record<string, unknown>).map(([k, v]) => (
        <div key={k}>
          <div className="text-xs font-semibold text-gray-500 mb-1">
            {humanizeKey(k)}
          </div>
          <JsonValue value={v} depth={depth + 1} />
        </div>
      ))}
    </div>
  )
}

// Outline-pill colors for the hero status chip (uppercase mono treatment).
function outcomePill(outcome?: string | null): string {
  const o = (outcome || '').toLowerCase()
  if (/(approv|pass|adopt|grant)/.test(o)) return 'border-emerald-300 bg-emerald-50 text-emerald-700'
  if (/(defer|table|postpon|continu|hold)/.test(o)) return 'border-amber-300 bg-amber-50 text-amber-700'
  if (/(den|reject|fail|veto|withdraw)/.test(o)) return 'border-rose-300 bg-rose-50 text-rose-700'
  return 'border-slate-300 bg-slate-50 text-slate-600'
}

function Section({
  title,
  icon,
  children,
}: {
  title: string
  icon?: React.ReactNode
  children: React.ReactNode
}) {
  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6">
      <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
        {icon}
        {title}
      </h2>
      {children}
    </div>
  )
}

// Frame analysis ("Where they disagreed"). competing_views is a stable AI shape:
//   { dominant_view, counter_views: [...] } where each view is
//   { view_label, problem_diagnosis, causal_story, proposed_remedy }.
// Render it as a narrative — the side's stance, then the worry / why / the ask —
// instead of a raw key/value dump. Falls back to the generic JsonValue for any
// unexpected shape so we never render an empty section.
const VIEW_SUBFIELDS: { key: string; label: string; hint: string; emphasize?: boolean }[] = [
  { key: 'problem_diagnosis', label: 'The worry', hint: "what's the concern?" },
  { key: 'causal_story', label: 'Why', hint: "what's behind it?" },
  { key: 'proposed_remedy', label: 'What they want', hint: 'the proposed fix', emphasize: true },
]

// Serif stack matching the homepage "story" typography (Newsreader → Georgia).
const CV_SERIF = { fontFamily: "'Newsreader', Georgia, 'Times New Roman', serif" } as const
// Body stack matching the homepage (DM Sans) so the detail page reads as the
// same product, not a stock-Tailwind screen.
const CV_FONT = { fontFamily: "'DM Sans', sans-serif" } as const

function ViewColumn({
  side,
  view,
  solo = false,
  unanimous = false,
  deferred = false,
  aligned = false,
  first = false,
  prevailed = false,
}: {
  side: 'prevailing' | 'other'
  view: Record<string, unknown>
  // `solo` = this is the only view (no opposing side), so it spans full width.
  solo?: boolean
  // `unanimous` = the vote tally confirms no dissent; only then do we say so.
  unanimous?: boolean
  // `deferred` = the outcome was a delay/continuance; the prevailing card is then
  // the deferral rationale, not a substantive winner, so relabel it as such.
  deferred?: boolean
  // `aligned` = this card is one of an opposing pair; render it as a 4-row CSS
  // subgrid (header + the three subfields) so the "The worry" / "Why" / "What
  // they want" rows line up horizontally with the other side regardless of how
  // much text each contains. Always emits all three subfield slots so the row
  // count matches across both cards.
  aligned?: boolean
  // `first` = the left card; `prevailed` = that card's view carried a recorded vote (#4421, utils/decisionViews).
  first?: boolean
  prevailed?: boolean
}) {
  const isPrev = side === 'prevailing'
  const accent = isPrev ? '#1d6b5f' : '#b8431f'
  const tint = isPrev ? '#e7f2ef' : '#fdeee7'
  const kicker = viewKicker({ first: first || solo, solo, prevailed, unanimous, deferred })
  const label = typeof view?.view_label === 'string' ? view.view_label : null
  // Who argued this side (populated by the extraction's `held_by` person_ids).
  const heldBy = Array.isArray(view?.held_by)
    ? (view.held_by as unknown[])
        .filter((p): p is string => typeof p === 'string' && p.trim().length > 0)
        .map(parseSpeaker)
    : []
  // Which organizations backed this side (`held_by_organizations` org_ids).
  const heldByOrgs = Array.isArray(view?.held_by_organizations)
    ? (view.held_by_organizations as unknown[])
        .filter((o): o is string => typeof o === 'string' && o.trim().length > 0)
        .map(parseOrgLabel)
    : []

  const rows = VIEW_SUBFIELDS.map(({ key, label: l, hint, emphasize }) => {
    const v = view?.[key]
    const has = typeof v === 'string' && Boolean(v.trim())
    // In aligned mode always emit the slot (even when empty) so both cards keep
    // an identical 3-row subfield structure and the subgrid rows stay in step.
    if (!has && !aligned) return null
    return (
      <div key={key} className={aligned ? 'mt-5 first:mt-0 md:mt-0' : 'mt-5 first:mt-0'}>
        {has && (
          <>
            <div className="text-[13px] font-semibold text-[#16201d]">
              {l} <span className="font-normal text-[#4f6f6f]">· {hint}</span>
            </div>
            <p
              className={`mt-1.5 whitespace-pre-line text-[14px] leading-relaxed ${
                emphasize ? 'font-semibold text-[#16201d]' : 'text-[#56635e]'
              }`}
            >
              {v}
              <EvidenceLink text={v} />
            </p>
          </>
        )}
      </div>
    )
  }).filter(Boolean)

  const hasContent = VIEW_SUBFIELDS.some(({ key }) => {
    const v = view?.[key]
    return typeof v === 'string' && Boolean(v.trim())
  })
  if (!label && !hasContent) return <JsonValue value={view} />

  // Kicker + title + speakers form the header (row 1 of the subgrid); the three
  // subfields follow as rows 2-4 so they align with the opposing card.
  const header = (
    <div>
      <span
        className="inline-flex items-center gap-2 rounded-full px-3 py-1 text-[11.5px] font-bold tracking-wide"
        style={{ background: tint, color: accent }}
      >
        <span className="h-1.5 w-1.5 rounded-full" style={{ background: accent }} />
        {kicker}
      </span>
      {label && (
        <h3 className="mt-3 text-[19px] font-semibold leading-tight text-[#16201d] sm:text-[22px]" style={CV_SERIF}>
          {label}
        </h3>
      )}
      {heldBy.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
          <span className="text-[11px] font-semibold text-[#4f6f6f]">Argued by</span>
          {heldBy.map((sp, i) => (
            <span key={i} className="inline-flex items-center gap-1.5">
              <Avatar speaker={sp} size={26} />
              <span className="text-[12.5px] font-medium text-[#16201d]">{sp.name}</span>
            </span>
          ))}
        </div>
      )}
      {heldByOrgs.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5">
          <span className="text-[11px] font-semibold text-[#4f6f6f]">Backed by</span>
          {heldByOrgs.map((org, i) => (
            <span
              key={i}
              className="inline-flex items-center gap-1 rounded-full bg-[#eef4f2] px-2.5 py-0.5 text-[12px] font-medium text-[#16201d]"
            >
              <BuildingOffice2Icon className="h-3.5 w-3.5 text-[#1d6b5f]" />
              {org}
            </span>
          ))}
        </div>
      )}
    </div>
  )

  return (
    <div
      className={`rounded-xl border border-[#e1ebe7] p-4 sm:p-5${
        aligned ? ' md:grid md:[grid-row:span_4] md:[grid-template-rows:subgrid]' : ''
      }`}
      style={{ borderLeftWidth: 4, borderLeftColor: accent, background: isPrev ? '#f6faf9' : '#fef8f5' }}
    >
      {header}
      {aligned ? rows : rows.length > 0 && <div className="mt-3">{rows}</div>}
    </div>
  )
}

// A delay/continuance outcome (deferred, tabled, postponed, continued, held).
const DEFERRAL_RE = /(defer|tabl|postpon|continu|\bhold\b|remand|recess)/i
function isDeferralOutcome(outcome?: string | null): boolean {
  return DEFERRAL_RE.test(outcome || '')
}

// An item the body only discussed or heard (no vote or action), e.g.
// "Discussion and Information Gathering" or "Information Received". The page
// then says "What was discussed", not "The decision" (release review rc.1).
const NO_ACTION_RE =
  /(discuss|informat|presentation|\breview|public (comment|testimony)|no action|update|briefing|received)/i
const ACTION_RE =
  /(approv|adopt|pass|den(y|ied)|reject|fail|tabl|defer|postpon|continu|authoriz|award|grant|veto|withdr)/i
// eslint-disable-next-line react-refresh/only-export-components
export function isNoActionOutcome(outcome?: string | null): boolean {
  const o = (outcome || '').trim()
  return !!o && NO_ACTION_RE.test(o) && !ACTION_RE.test(o)
}

// The hero chip always names what it shows, and says so when no outcome was
// recorded rather than drawing nothing (release review rc.1).
// eslint-disable-next-line react-refresh/only-export-components
export function outcomeChipLabel(outcome?: string | null): string {
  const o = (outcome || '').trim()
  return o ? `Outcome: ${o}` : 'Outcome: not recorded'
}

// Banner that frames a delay as an accountable decision (not a non-event).
function DeferralNotice({ outcome }: { outcome?: string | null }) {
  const label = (outcome || '').trim() || 'Deferred'
  return (
    <div
      className="mb-6 flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3.5"
      style={CV_FONT}
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        className="mt-0.5 shrink-0 text-amber-600"
        aria-hidden
      >
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <div>
        <div className="text-[13.5px] font-semibold text-amber-900">
          Deferred, not decided — “{label}”
        </div>
        <p className="mt-1 text-[13px] leading-snug text-amber-800">
          The body chose to delay rather than approve or reject this item. A deferral is
          still a decision: it postpones the outcome and items can stall across meetings —
          worth tracking who moved to wait and whether it ever comes back.
        </p>
      </div>
    </div>
  )
}

// One occurrence of an item across meetings (from /decision/:id/thread).
interface ThreadItem {
  event_decision_id: string
  headline?: string | null
  outcome?: string | null
  meeting_name?: string | null
  meeting_date?: string | null
  is_current: boolean
  prevailing_label?: string | null
  counter_labels: string[]
}

// Cross-meeting lifecycle of the SAME item: a deferred item that returns later
// reads as one story. Renders only when the item appears in 2+ meetings.
function DecisionThread({ id }: { id: string }) {
  const [showPositions, setShowPositions] = useState(false)
  const { data } = useQuery({
    queryKey: ['decision-thread', id],
    queryFn: async () => (await api.get(`/decision/${id}/thread`)).data as ThreadItem[],
  })
  const items = data ?? []
  if (items.length < 2) return null

  const hasPositions = items.some((it) => it.prevailing_label || it.counter_labels.length > 0)
  const anyDelay = items.some((it) => isDeferralOutcome(it.outcome))

  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6" style={CV_FONT}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[12px] font-bold text-[#1d6b5f]">
          <CalendarIcon className="h-4 w-4" /> This item across {items.length} meetings
        </div>
        {hasPositions && (
          <button
            type="button"
            onClick={() => setShowPositions((s) => !s)}
            className="text-[12.5px] font-medium text-[#1d6b5f] hover:underline"
          >
            {showPositions ? 'Hide positions' : 'Show positions for / against'}
          </button>
        )}
      </div>
      {anyDelay && (
        <p className="mt-1 text-[12.5px] text-[#5f6b66]">
          Includes a delay — follow how it moved from meeting to meeting.
        </p>
      )}

      <ol className="mt-4">
        {items.map((it, i) => {
          const delay = isDeferralOutcome(it.outcome)
          const dateLabel = it.meeting_date
            ? new Date(`${it.meeting_date}T00:00:00`).toLocaleDateString()
            : '—'
          return (
            <li key={it.event_decision_id} className="flex gap-3 pb-5 last:pb-0">
              {/* timeline rail */}
              <div className="flex flex-col items-center pt-1">
                <span
                  className={`h-3 w-3 shrink-0 rounded-full ring-2 ring-white ${delay ? 'bg-amber-500' : 'bg-[#1d6b5f]'}`}
                />
                {i < items.length - 1 && <span className="mt-1 w-px flex-1 bg-[#e1ebe7]" />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="text-[13px] font-semibold text-[#16201d]">{dateLabel}</span>
                  {it.outcome && (
                    <span
                      className={`rounded-full border px-2 py-0.5 font-mono text-[10.5px] font-semibold ${outcomePill(it.outcome)}`}
                    >
                      {it.outcome}
                    </span>
                  )}
                  {it.meeting_name && <span className="text-[12px] text-[#5f6b66]">{it.meeting_name}</span>}
                  {it.is_current && (
                    <span className="rounded-full bg-[#e8f4f4] px-2 py-0.5 text-[10.5px] font-semibold text-[#1d6b5f]">
                      This page
                    </span>
                  )}
                </div>
                {it.headline &&
                  (it.is_current ? (
                    <div className="mt-0.5 text-[13.5px] font-medium text-[#16201d]">{it.headline}</div>
                  ) : (
                    <Link
                      to={`/decisions/${it.event_decision_id}`}
                      className="mt-0.5 block text-[13.5px] text-[#1d6b5f] hover:underline"
                    >
                      {it.headline}
                    </Link>
                  ))}
                {showPositions && (it.prevailing_label || it.counter_labels.length > 0) && (
                  <div className="mt-2 space-y-1 rounded-lg bg-[#f6faf9] p-2.5 text-[12.5px] leading-snug">
                    {it.prevailing_label && (
                      <div>
                        <span className="font-semibold text-[#1d6b5f]">For / prevailed: </span>
                        <span className="text-[#56635e]">{it.prevailing_label}</span>
                      </div>
                    )}
                    {it.counter_labels.map((c, j) => (
                      <div key={j}>
                        <span className="font-semibold text-[#b8431f]">Against: </span>
                        <span className="text-[#56635e]">{c}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </li>
          )
        })}
      </ol>
    </div>
  )
}

function CompetingViews({
  data,
  unanimous = false,
  deferred = false,
  outcome = null,
  yes = 0,
  no = 0,
}: {
  data: unknown
  unanimous?: boolean
  deferred?: boolean
  // The decision's outcome and recorded vote: "The prevailing view" needs both (#4421).
  outcome?: string | null
  yes?: number
  no?: number
}) {
  const fallback = (value: unknown) => (
    <Section title="Where they disagreed" icon={<UsersIcon className="h-5 w-5" />}>
      <JsonValue value={value} />
    </Section>
  )
  if (!data || typeof data !== 'object') return fallback(data)
  const cv = data as Record<string, unknown>
  const dominant =
    cv.dominant_view && typeof cv.dominant_view === 'object'
      ? (cv.dominant_view as Record<string, unknown>)
      : null
  const counters = Array.isArray(cv.counter_views)
    ? (cv.counter_views.filter((c) => c && typeof c === 'object') as Record<string, unknown>[])
    : []
  // Optional editorial lead-in; only shown if the extraction supplies one.
  const debate =
    typeof cv.central_question === 'string'
      ? cv.central_question
      : typeof cv.debate === 'string'
        ? cv.debate
        : null

  // Recognized neither side -> generic fallback, so we never drop content.
  if (!dominant && counters.length === 0) return fallback(data)

  // Left column = the prevailing view (or the first stated view if there's no
  // explicit dominant); remaining views stack on the right as other views (#4421 names them).
  const leftView = dominant ?? counters[0]
  const rightViews = dominant ? counters : counters.slice(1)
  // No opposing view was captured -> nothing to contrast, so render the one view
  // full width and drop the "where they disagreed" framing. Only call it
  // "Unanimous" when the vote tally actually confirms no dissent; otherwise it's
  // just the prevailing view (a split vote may have only one captured framing).
  const single = rightViews.length === 0
  // Exactly one opposing view -> render the pair as an aligned subgrid so the
  // matching subfields line up across the two cards.
  const aligned = rightViews.length === 1
  const prevailed = Boolean(dominant) && viewPrevailed(outcome, yes, no, dominant?.proposed_remedy)
  const eyebrow = viewsEyebrow({ single, prevailed, unanimous })

  // When the body voted unanimously yet the discussion still recorded an opposing
  // view, make that tension explicit instead of leaving the reader to connect the
  // vote tally (a separate card) with this one. Only name the community when the
  // counter view actually reads as resident/public pushback; otherwise stay neutral.
  const showUnanimousContrast = unanimous && !single
  const counterText = rightViews
    .flatMap((v) => [v.view_label, ...(Array.isArray(v.held_by) ? v.held_by : [])])
    .filter((s): s is string => typeof s === 'string')
    .join(' ')
  const dissentIsCommunity =
    /\b(resident|neighbor|communit|public|homeowner|constituent|citizen)/i.test(counterText)
  const contrastText = dissentIsCommunity
    ? 'Passed unanimously — but residents raised objections.'
    : 'Passed unanimously — but objections were raised in the discussion.'

  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6">
      <div className="text-[12px] font-bold text-[#1d6b5f]">
        {eyebrow}
      </div>

      {showUnanimousContrast && (
        <div
          className="mt-3 flex items-start gap-2 rounded-lg border border-[#f6d8c8] bg-[#fdf3ee] px-3.5 py-2.5 text-[13px] font-medium leading-snug text-[#9a4422]"
          style={CV_FONT}
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            className="mt-[1px] shrink-0"
            aria-hidden
          >
            <path
              d="M12 9v4m0 4h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span>{contrastText}</span>
        </div>
      )}

      {debate && (
        <div className="mt-4">
          <div className="text-[13px] text-[#5f6b66]">The debate</div>
          <p className="mt-1 whitespace-pre-line text-[22px] leading-snug text-[#16201d]" style={CV_SERIF}>
            {debate}
          </p>
        </div>
      )}

      <div className="my-5 border-t border-[#e1ebe7]" />

      {/* When it's a clean two-sided comparison (one prevailing + one counter),
          align the cards row-for-row via subgrid so "The worry" / "Why" / "What
          they want" line up across both sides. With multiple counter-views the
          right side is a stack, so we fall back to independent cards. */}
      <div
        className={
          single
            ? ''
            : aligned
            ? 'grid gap-x-4 gap-y-5 md:grid-cols-2 md:[grid-template-rows:auto_auto_auto_auto]'
            : 'grid items-start gap-4 md:grid-cols-2'
        }
      >
        <ViewColumn
          side={dominant ? 'prevailing' : 'other'}
          view={leftView}
          solo={single}
          unanimous={unanimous}
          deferred={deferred}
          aligned={aligned}
          first
          prevailed={prevailed}
        />
        {aligned ? (
          <ViewColumn side="other" view={rightViews[0]} aligned prevailed={prevailed} />
        ) : (
          rightViews.length > 0 && (
            <div className="space-y-4">
              {rightViews.map((c, i) => (
                <ViewColumn key={i} side="other" view={c} prevailed={prevailed} />
              ))}
            </div>
          )
        )}
      </div>

      <div className="mt-6 flex items-center justify-between gap-3 border-t border-[#e1ebe7] pt-3 text-[12.5px]">
        <span className="flex items-center gap-1.5 text-[#5f6b66]">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
            <path d="M4 6h16M4 12h16M4 18h10" strokeLinecap="round" />
          </svg>
          Summarized from the meeting transcript
        </span>
        <Link to="/search?types=meeting_documents" className="shrink-0 font-medium text-[#1d6b5f] hover:underline">
          Read the discussion →
        </Link>
      </div>
    </div>
  )
}

// Voices in the room (human_element) — puts faces to the testimony.
// `Speaker`/`parseSpeaker` (slug → display name + role + initials avatar) live in
// ../lib/speakers, shared with StoryCard's compact "Voices" attribution row.
//
// Org ids are descriptive slugs too (e.g. "tuscaloosa_housing_authority_0177256"
// or "smith_development_llc_0177256"). Derive a clean display label: drop a trailing
// geoid, title-case words, and upper-case common org acronyms.
const ORG_ACRONYMS = new Set(['llc', 'llp', 'inc', 'lp', 'pc', 'hoa', 'dba', 'usa', 'us'])

function parseOrgLabel(id: string): string {
  const toks = id.split('_').filter(Boolean)
  while (toks.length && /^\d+$/.test(toks[toks.length - 1])) toks.pop() // drop trailing geoid
  const label = toks
    .map((t) =>
      ORG_ACRONYMS.has(t.toLowerCase())
        ? t.toUpperCase()
        : t.charAt(0).toUpperCase() + t.slice(1),
    )
    .join(' ')
  return label || 'Organization'
}

function Avatar({ speaker, size = 40 }: { speaker: Speaker; size?: number }) {
  return (
    <span
      className="flex shrink-0 items-center justify-center rounded-full font-bold"
      style={{
        width: size,
        height: size,
        background: speaker.color.bg,
        color: speaker.color.fg,
        fontSize: Math.round(size * 0.36),
      }}
      title={speaker.name}
      aria-hidden
    >
      {speaker.initials}
    </span>
  )
}

interface Story {
  person_id?: string
  story_headline?: string
  story_detail?: string
  why_it_mattered_to_the_decision?: string
}

// One side of emotional_tone: { intensity, plain_summary, primary_emotions[] }.
function ToneSide({ label, accent, side }: { label: string; accent: string; side: Record<string, unknown> }) {
  const intensity = typeof side.intensity === 'string' ? side.intensity : null
  const summary = typeof side.plain_summary === 'string' ? side.plain_summary : null
  const emotions = Array.isArray(side.primary_emotions)
    ? (side.primary_emotions.filter((e) => typeof e === 'string') as string[])
    : []
  if (!intensity && !summary && emotions.length === 0) return null
  return (
    <div className="rounded-xl border border-[#e1ebe7] p-4" style={{ borderLeftWidth: 4, borderLeftColor: accent }}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[12px] font-bold" style={{ color: accent }}>
          {label}
        </span>
        {intensity && <span className="text-[11.5px] font-medium text-[#5f6b66]">Intensity: {intensity}</span>}
      </div>
      {emotions.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {emotions.map((e) => (
            <span key={e} className="rounded-full bg-[#f3f7f6] px-2 py-0.5 text-[11.5px] text-[#56635e]">
              {e}
            </span>
          ))}
        </div>
      )}
      {summary && (
        <p className="mt-2 text-[13px] leading-relaxed text-[#56635e]">
          {summary}
          <EvidenceLink text={summary} />
        </p>
      )}
    </div>
  )
}

function HumanElement({ data }: { data: unknown }) {
  if (!data || typeof data !== 'object') return null
  const he = data as Record<string, unknown>
  const stories = Array.isArray(he.personal_stories)
    ? (he.personal_stories.filter((s) => s && typeof s === 'object') as Story[])
    : []
  const tone = he.emotional_tone && typeof he.emotional_tone === 'object' ? (he.emotional_tone as Record<string, unknown>) : null
  const sup = tone && tone.supporters && typeof tone.supporters === 'object' ? (tone.supporters as Record<string, unknown>) : null
  const opp = tone && tone.opponents && typeof tone.opponents === 'object' ? (tone.opponents as Record<string, unknown>) : null
  const humor = Array.isArray(he.humor_and_light_moments)
    ? (he.humor_and_light_moments.filter((h) => h && typeof h === 'object') as Record<string, unknown>[])
    : []

  // Recognized nothing structured -> generic fallback so content is never dropped.
  if (stories.length === 0 && !sup && !opp && humor.length === 0) {
    return (
      <Section title="Human Element" icon={<UsersIcon className="h-5 w-5" />}>
        <JsonValue value={data} />
      </Section>
    )
  }

  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6">
      <div className="flex items-center gap-2 text-[12px] font-bold text-[#1d6b5f]">
        <UsersIcon className="h-4 w-4" /> Voices in the room
      </div>

      {stories.length > 0 && (
        <ul className="mt-4 space-y-5">
          {stories.map((s, i) => {
            const sp = parseSpeaker(s.person_id || 'speaker')
            return (
              <li key={i} className="flex gap-3">
                <Avatar speaker={sp} />
                <div className="min-w-0">
                  <div className="flex flex-wrap items-baseline gap-x-2">
                    <span className="text-[15px] font-semibold text-[#16201d]">{sp.name}</span>
                    {sp.role && <span className="text-[12px] text-[#5f6b66]">{sp.role}</span>}
                  </div>
                  {s.story_headline && <div className="mt-0.5 text-[13.5px] font-medium text-[#16201d]">{s.story_headline}</div>}
                  {s.story_detail && (
                    <p className="mt-1 text-[13.5px] leading-relaxed text-[#56635e]">
                      {s.story_detail}
                      <EvidenceLink text={s.story_detail} />
                    </p>
                  )}
                  {s.why_it_mattered_to_the_decision && (
                    <p className="mt-1.5 border-l-2 border-[#e1ebe7] pl-3 text-[12.5px] italic leading-relaxed text-[#5f6b66]">
                      Why it mattered: {s.why_it_mattered_to_the_decision}
                    </p>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {(sup || opp) && (
        <div className={stories.length > 0 ? 'mt-6 border-t border-[#e1ebe7] pt-5' : 'mt-4'}>
          <div className="text-[12.5px] font-semibold text-[#16201d]">How the room felt</div>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            {sup && <ToneSide label="Supporters" accent="#1d6b5f" side={sup} />}
            {opp && <ToneSide label="Opponents" accent="#b8431f" side={opp} />}
          </div>
        </div>
      )}

      {humor.length > 0 && (
        <div className="mt-6 border-t border-[#e1ebe7] pt-4">
          <div className="text-[12.5px] font-semibold text-[#16201d]">Lighter moments</div>
          <ul className="mt-2 space-y-2">
            {humor.map((h, i) => {
              const sp = typeof h.speaker_id === 'string' ? parseSpeaker(h.speaker_id) : null
              return (
                <li key={i} className="flex items-start gap-2 text-[13px] leading-relaxed text-[#56635e]">
                  <span aria-hidden>😄</span>
                  <span>
                    {typeof h.summary === 'string' ? h.summary : ''}
                    {sp && <span className="text-[#5f6b66]"> — {sp.name}</span>}
                    {typeof h.summary === 'string' && <EvidenceLink text={h.summary} />}
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </div>
  )
}

// "Key Takeaways" (smart_brevity). Render the AI fields as an editorial brief:
// the lead in serif, then labelled prose sections.
//
// `by_the_numbers` is rendered as a full-width text section (matching "The big
// picture") rather than stat chips. Vote tallies are stripped out because the
// result already has its own "The vote" panel below — no need to repeat it.
function isVoteClause(c: string): boolean {
  const tally = /\b\d+\s*[-–]\s*\d+\b/.test(c)
  const voteWord =
    /\b(pass(ed|es)?|fail(ed|s)?|carried|unanimous|ayes?|nays?|in favor|opposed|abstain|motion)\b/i.test(c)
  return /\bvotes?\b/i.test(c) || (tally && voteWord)
}

function byTheNumbersText(s: string | null): string {
  if (!s) return ''
  return s
    .split(/;\s*/)
    .map((c) => c.trim())
    .filter((c) => c && !isVoteClause(c))
    .join('; ')
    .trim()
}

// The committee/council decision itself, first on the page (#5365). The neutral
// slate accent marks it as the factual outcome, distinct from the green "why it
// matters" callout in Key Takeaways.
function DecisionBlock({ statement, label }: { statement: string; label: string }) {
  return (
    <div
      className="mb-4 rounded-xl border-l-4 border-[#94a3a0] bg-white px-4 py-3 shadow-sm"
      data-testid="decision-statement"
    >
      <h2 className="mb-1 text-[13px] font-semibold text-[#56635e]" style={CV_FONT}>{label}</h2>
      <p className="whitespace-pre-line text-[15px] leading-relaxed text-[#16201d]">{statement}</p>
    </div>
  )
}

/** The takeaways without any that repeat the decision word for word: the page already shows it (#5365). */
function withoutDecisionText(sb: unknown, statement?: string | null): Record<string, unknown> {
  if (!sb || typeof sb !== 'object') return {}
  const said = (statement || '').trim()
  return Object.fromEntries(
    Object.entries(sb).filter(([, v]) => !(said && typeof v === 'string' && v.trim() === said)),
  )
}

// A long headline is set smaller on a phone, so the start of the decision stays
// on the first screen (#5365). 114 of 12,840 headlines were this long on 2026-12-25.
function headlinePhoneSize(headline?: string | null): string {
  return (headline || '').length > 110 ? 'text-[1.5rem]' : 'text-[2rem]'
}

// One short line: an AI wrote this, check the recording. The model, the date and
// the record number open on a tap (#5365).
function AiNote({ decision }: { decision: DecisionDetail }) {
  const [open, setOpen] = useState(false)
  const p = decision.provenance
  const provenance: Provenance = {
    ...p,
    model: p?.model || decision.source_ai_model,
    generated_at: p?.generated_at || decision.extracted_at,
  }
  return (
    <div className="text-[13px] text-[#56635e]" data-testid="ai-notice">
      <div className="flex flex-wrap items-center gap-x-4">
        <p className="flex items-center gap-1">
          <SparklesIcon className="h-4 w-4 shrink-0 text-[#1d6b5f]" aria-hidden />
          <span>
            Written by an AI. <RecordingTextLink>Check the recording</RecordingTextLink>.
          </span>
        </p>
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="min-h-[44px] underline decoration-dotted underline-offset-2 hover:text-[#16201d] sm:min-h-[32px]"
        >
          {open ? 'Hide details' : 'Details'}
          <span className="sr-only"> about how this was written</span>
        </button>
        <ReportMistake
          about={{
            recordType: 'decision',
            recordId: decision.event_decision_id,
            stateCode: decision.state_code,
            place: decision.jurisdiction_name,
          }}
        />
      </div>
      {open && <ProvenancePanel provenance={provenance} recordNumber={decision.c1_event_id} />}
    </div>
  )
}

function SBSection({ label, body }: { label: string; body: string }) {
  return (
    <div className="mt-5 first:mt-0">
      <div className="mb-1.5 text-[11px] font-semibold text-[#5f6b66]">
        {label}
      </div>
      <p className="whitespace-pre-line text-[15px] leading-relaxed text-[#56635e]">{body}</p>
    </div>
  )
}

function SmartBrevityBody({
  sb,
  asOf,
}: {
  sb: Record<string, unknown>
  /** The meeting date: "what's next" was written then, so it is labelled as of that day. */
  asOf?: string | null
}) {
  const str = (k: string) =>
    typeof sb[k] === 'string' && (sb[k] as string).trim() ? (sb[k] as string).trim() : null
  const lead = str('one_big_thing')
  const byNumbers = byTheNumbersText(str('by_the_numbers'))
  const sections: [string, string | null][] = [
    ['Why it matters', str('why_it_matters')],
    ['The big picture', str('big_picture')],
    ['The case for', str('for_it_summary')],
    ['The case against', str('against_it_summary')],
    [asOf ? `What was expected next, as of ${asOf}` : "What's next", str('whats_next')],
  ]
  const [why, big, ...restSections] = sections

  // Unexpected/empty shape -> defer to the generic renderer so nothing is dropped.
  if (!lead && !byNumbers && sections.every(([, v]) => !v)) {
    return <JsonValue value={sb} />
  }

  return (
    <div>
      {lead && (
        <p className="mb-1 text-[24px] font-semibold leading-snug text-[#16201d]" style={CV_SERIF}>
          {lead}
        </p>
      )}
      {why[1] && (
        <div className="mt-4 rounded-xl border-l-4 border-[#1d6b5f] bg-[#e7f2ef] px-4 py-3.5">
          <div className="mb-1 text-[11px] font-semibold text-[#1d6b5f]">
            Why it matters
          </div>
          <p className="whitespace-pre-line text-[15px] leading-relaxed text-[#16201d]">
            {why[1]}
            <EvidenceLink text={why[1]} />
          </p>
        </div>
      )}
      {byNumbers && <SBSection label="By the numbers" body={byNumbers} />}
      {big[1] && <SBSection label={big[0]} body={big[1]} />}
      {restSections.map(([label, body]) => (body ? <SBSection key={label} label={label} body={body} /> : null))}
    </div>
  )
}

// Visual vote result (idea from the PolicyDecision mockup): big yes/no figures,
// a Passed/Failed badge, and a colored cell strip — from the real vote_tally.
function VoteResult({ votes }: { votes: [string, number][] }) {
  const get = (k: string) => votes.find(([l]) => l.toLowerCase() === k)?.[1] ?? 0
  const yes = get('yes')
  const no = get('no')
  const others = votes.filter(([l]) => !['yes', 'no'].includes(l.toLowerCase()))
  const passed = yes > no
  const cells = [...Array(yes).fill('y'), ...Array(no).fill('n')] as string[]
  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-lg font-bold text-gray-900">
          <ChartBarIcon className="h-5 w-5 text-[#1d6b5f]" />
          The vote
        </h2>
        <span
          className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
            passed ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
          }`}
        >
          {passed ? 'Passed' : 'Failed'}
        </span>
      </div>
      <div className="flex items-end gap-2" style={CV_SERIF}>
        <span className="text-4xl font-semibold text-emerald-600">{yes}</span>
        <span className="pb-1 text-sm text-gray-500">Yes</span>
        <span className="px-1 pb-1 text-gray-300">·</span>
        <span className="text-4xl font-semibold text-rose-500">{no}</span>
        <span className="pb-1 text-sm text-gray-500">No</span>
        {others.map(([l, c]) => (
          <span key={l} className="flex items-end gap-2">
            <span className="px-1 pb-1 text-gray-300">·</span>
            <span className="text-4xl font-semibold text-gray-500">{c}</span>
            <span className="pb-1 text-sm text-gray-500 capitalize">{l}</span>
          </span>
        ))}
      </div>
      {cells.length > 0 && cells.length <= 40 && (
        <div className="mt-4 flex gap-1.5">
          {cells.map((v, i) => (
            <div
              key={i}
              className={`grid h-8 flex-1 place-items-center rounded-md text-sm font-bold text-white ${
                v === 'y' ? 'bg-emerald-500' : 'bg-rose-400'
              }`}
            >
              {v === 'y' ? '✓' : '–'}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// "Related decisions" rail — similar items by shared theme / body, from
// /api/decision/{id}/related (our metadata, not a video platform).
interface RelatedItem {
  event_decision_id: string
  headline?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  primary_theme?: string | null
  outcome?: string | null
  shared_theme?: boolean
  shared_jurisdiction?: boolean
}

function RelatedDecisions({ id }: { id: string }) {
  const { data } = useQuery({
    queryKey: ['decision-related', id],
    enabled: !!id,
    staleTime: 5 * 60 * 1000,
    queryFn: async () => (await api.get(`/decision/${id}/related`)).data as RelatedItem[],
  })
  const items = data ?? []
  if (items.length === 0) return null
  return (
    <div className="mb-6">
      <div className="mb-3 flex items-center gap-2">
        <UsersIcon className="h-5 w-5 text-[#1d6b5f]" />
        <h2 className="text-lg font-bold text-gray-900">Related decisions</h2>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {items.map((it) => {
          const tags = [
            it.shared_theme ? it.primary_theme : null,
            it.shared_jurisdiction ? it.jurisdiction_name : null,
          ].filter(Boolean) as string[]
          return (
            <Link
              key={it.event_decision_id}
              to={`/decisions/${it.event_decision_id}`}
              className="group flex flex-col rounded-xl border border-gray-200 bg-white p-4 transition-colors hover:border-[#1d6b5f]/40 hover:bg-[#f7fafb]"
            >
              <div className="line-clamp-2 text-sm font-semibold text-gray-900 group-hover:text-[#1d6b5f]" style={CV_SERIF}>
                {it.headline || 'Decision'}
              </div>
              <div className="mt-1 text-[12px] text-gray-500">
                {[it.jurisdiction_name, expandStateName(it.state_code)].filter(Boolean).join(', ')}
                {it.outcome ? ` · ${it.outcome}` : ''}
              </div>
              {tags.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {tags.slice(0, 2).map((t) => (
                    <span key={t} className="rounded-full bg-[#e7f2ef] px-2 py-0.5 text-[10.5px] font-medium text-[#1d6b5f]">
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </Link>
          )
        })}
      </div>
    </div>
  )
}

// Full recording + searchable transcript, collapsed by default and lazily
// mounted on expand so the heavy embed never blocks the read or double-loads
// alongside the evidence popout.
function WatchAndVerify({
  videoId,
  caption,
  targetText,
}: {
  videoId: string
  caption?: string
  targetText?: string
}) {
  const [open, setOpen] = useState(false)
  return (
    <details
      className="mb-6 rounded-lg bg-white shadow-sm"
      onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}
    >
      <summary className="flex cursor-pointer list-none items-center gap-2 p-6 text-lg font-bold text-gray-900">
        <FilmIcon className="h-5 w-5 text-[#1d6b5f]" />
        Watch &amp; verify
        <span className="text-sm font-normal text-gray-500">full recording + transcript</span>
      </summary>
      {open && (
        <div className="px-2 pb-2 sm:px-4 sm:pb-4">
          <MeetingPlayer videoId={videoId} caption={caption} targetText={targetText} targetIsItem />
        </div>
      )}
    </details>
  )
}

// Header meta-row document chips: agenda + minutes (+ any future doc types).
//
// HONESTY: never fabricate a link or a date. A present document renders a teal
// link chip to its real external `url`; an absent one renders a MUTED, non-link
// chip ("No agenda" / "Minutes not yet published") so the gap is explicit rather
// than hidden. `body_name` (a terse source key) is intentionally not displayed.
function pickDoc(docs: DecisionDocument[], type: string): DecisionDocument | undefined {
  return docs.find((d) => d.document_type === type)
}

// Clicking a document chip launches the PDF inline in a centered modal popout
// (react-pdf), mirroring how "Watch recording" pops the video. When no viewer
// provider is mounted we degrade to opening the original in a new tab.
function DocLinkChip({ label, type, url }: { label: string; type: string; url: string }) {
  const viewer = useDocumentViewer()
  if (viewer) {
    return (
      <button
        type="button"
        onClick={() => {
          withSpan('decision_detail.open_document', () => {}, { 'document.type': type })
          viewer.openDocument({ url, label })
        }}
        className="flex items-center gap-1.5 font-medium text-[#1d6b5f] hover:text-[#155448]"
      >
        <DocumentTextIcon className="h-4 w-4" />
        {label}
      </button>
    )
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      onClick={() =>
        withSpan('decision_detail.open_document', () => {}, { 'document.type': type })
      }
      className="flex items-center gap-1.5 font-medium text-[#1d6b5f] hover:text-[#155448]"
    >
      <DocumentTextIcon className="h-4 w-4" />
      {label}
    </a>
  )
}

function MutedDocChip({ label, title }: { label: string; title?: string }) {
  return (
    <span
      className="flex cursor-default items-center gap-1.5 text-[#576664]"
      title={title}
    >
      <DocumentIcon className="h-4 w-4 opacity-60" />
      {label}
    </span>
  )
}

function MeetingDocuments({ decision }: { decision: DecisionDetail }) {
  const docs = Array.isArray(decision.documents) ? decision.documents : []
  const agenda = pickDoc(docs, 'agenda')
  const minutes = pickDoc(docs, 'minutes')
  const hasAgenda = decision.has_agenda === true || !!agenda
  const hasMinutes = decision.has_minutes === true || !!minutes
  // Future-proofing: any doc that isn't agenda/minutes renders as its own chip.
  const others = docs.filter(
    (d) => d.document_type !== 'agenda' && d.document_type !== 'minutes',
  )

  return (
    <>
      {hasAgenda && agenda ? (
        <DocLinkChip label="Agenda" type="agenda" url={agenda.url} />
      ) : (
        <MutedDocChip label="No agenda" title="No agenda was published for this meeting." />
      )}
      {hasMinutes && minutes ? (
        <DocLinkChip label="Minutes" type="minutes" url={minutes.url} />
      ) : decision.expected_minutes_date ? (
        (() => {
          // Date-only string: anchor at local midnight (same as other date-only
          // values on this page) so the displayed day doesn't shift by timezone.
          const expected = new Date(`${decision.expected_minutes_date}T00:00:00`)
          const expectedLabel = expected.toLocaleDateString()
          // "Overdue" once the estimate has elapsed (compare date-only, ignore time).
          const today = new Date()
          today.setHours(0, 0, 0, 0)
          const overdue = expected.getTime() < today.getTime()
          const lag = decision.minutes_typical_lag_days
          const sampleN = decision.minutes_lag_sample_n
          const lagPhrase =
            lag != null ? `${lag}-day` : null
          const title =
            lagPhrase != null && sampleN != null
              ? `Estimated from the typical ${lagPhrase} gap between meeting and posted minutes for this jurisdiction (n=${sampleN}).`
              : 'Estimated from the typical gap between meeting and posted minutes for this jurisdiction.'
          return (
            <MutedDocChip
              label={
                overdue
                  ? `Minutes overdue (expected ~${expectedLabel})`
                  : `Minutes expected ~${expectedLabel}`
              }
              title={title}
            />
          )
        })()
      ) : (
        <MutedDocChip
          label="Minutes not yet published"
          title="Minutes haven't been published for this meeting yet."
        />
      )}
      {others.map((d, i) => (
        <DocLinkChip
          key={`${d.document_type}-${i}`}
          label={humanizeKey(d.document_type)}
          type={d.document_type}
          url={d.url}
        />
      ))}
    </>
  )
}

// Official record: the PARSED agenda/minutes content (item numbers, motions,
// recorded votes) extracted from the meeting's agenda/minutes documents. Renders
// only when at least one document was enriched for this meeting.
function MeetingRecordCard({ record }: { record?: MeetingRecordEntry[] | null }) {
  const entries = Array.isArray(record) ? record.filter((e) => e && e.doc_kind) : []
  if (entries.length === 0) return null
  return (
    <div className="bg-white rounded-lg shadow-sm p-6 mb-6" style={CV_FONT}>
      <div className="flex items-center gap-2 text-[12px] font-bold text-[#1d6b5f]">
        <DocumentTextIcon className="h-4 w-4" /> Official record
      </div>
      <p className="mt-1 text-[12.5px] text-[#5f6b66]">
        Straight from the meeting’s agenda &amp; minutes — item numbers, motions, and recorded votes.
      </p>
      <div className="mt-4 space-y-5">
        {entries.map((e, i) => {
          const items = Array.isArray(e.agenda_items) ? e.agenda_items : []
          const motions = Array.isArray(e.motions) ? e.motions : []
          const votes = Array.isArray(e.recorded_votes) ? e.recorded_votes : []
          const legs = Array.isArray(e.legislation_numbers) ? e.legislation_numbers : []
          const url = Array.isArray(e.source_urls) && e.source_urls.length ? e.source_urls[0] : null
          return (
            <div key={i} className="rounded-xl border border-[#e1ebe7] p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[12px] font-bold text-[#16201d]">
                  {e.doc_kind === 'minutes' ? 'Minutes' : 'Agenda'}
                  {e.meeting_body ? <span className="font-normal text-[#5f6b66]"> · {e.meeting_body}</span> : null}
                </span>
                {url && (
                  <a href={url} target="_blank" rel="noopener noreferrer" className="text-[12.5px] font-medium text-[#1d6b5f] hover:underline">
                    Source document →
                  </a>
                )}
              </div>

              {items.length > 0 && (
                <details className="mt-3 group">
                  <summary className="cursor-pointer text-[13px] font-semibold text-[#16201d]">
                    {items.length} agenda items
                    <span className="font-normal text-[#4f6f6f]"> · click to expand</span>
                  </summary>
                  <ol className="mt-2 space-y-1.5">
                    {items.map((it, j) => (
                      <li key={j} className="flex gap-2 text-[13px] leading-snug text-[#56635e]">
                        {it.item_number ? (
                          <span className="shrink-0 font-mono text-[11.5px] text-[#1d6b5f]">{it.item_number}</span>
                        ) : null}
                        <span>
                          {it.title}
                          {it.disposition ? (
                            <span className="ml-1.5 rounded-full bg-[#f3f7f6] px-1.5 py-0.5 text-[11px] font-medium text-[#16201d]">
                              {it.disposition}
                            </span>
                          ) : null}
                        </span>
                      </li>
                    ))}
                  </ol>
                </details>
              )}

              {motions.length > 0 && (
                <div className="mt-3">
                  <div className="text-[13px] font-semibold text-[#16201d]">Motions ({motions.length})</div>
                  <ul className="mt-1.5 space-y-1 text-[12.5px] leading-snug text-[#56635e]">
                    {motions.slice(0, 8).map((m, j) => (
                      <li key={j}>
                        {m.text || m.on_item || 'Motion'}
                        {m.moved_by ? <span className="text-[#5f6b66]"> — moved by {m.moved_by}{m.seconded_by ? `, 2nd ${m.seconded_by}` : ''}</span> : null}
                      </li>
                    ))}
                    {motions.length > 8 && <li className="text-[#4f6f6f]">…and {motions.length - 8} more</li>}
                  </ul>
                </div>
              )}

              {votes.length > 0 && (
                <div className="mt-3">
                  <div className="text-[13px] font-semibold text-[#16201d]">Recorded votes</div>
                  <ul className="mt-1.5 space-y-1 text-[12.5px] text-[#56635e]">
                    {votes.slice(0, 8).map((v, j) => (
                      <li key={j}>
                        {v.on_item ? <span>{v.on_item}: </span> : null}
                        <span className="tabular-nums">{v.yes ?? '–'}–{v.no ?? '–'}{v.abstain ? ` (${v.abstain} abstain)` : ''}</span>
                        {v.result ? <span className="ml-1.5 font-medium text-[#16201d]">{v.result}</span> : null}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {legs.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <span className="text-[12px] font-semibold text-[#16201d]">Legislation:</span>
                  {legs.slice(0, 12).map((l, j) => (
                    <span key={j} className="rounded-full bg-[#f3f7f6] px-2 py-0.5 font-mono text-[11px] text-[#56635e]">{l}</span>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function DecisionDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const routerLoc = useLocation()
  // Go back to wherever the user came from (homepage, search, a related card…),
  // falling back to /search only on a direct/cold load with no in-app history.
  const goBack = () => {
    if (routerLoc.key && routerLoc.key !== 'default') navigate(-1)
    else navigate('/search')
  }

  const { data: decision, isLoading, error } = useQuery<DecisionDetail>({
    queryKey: ['decision', id],
    queryFn: async () => {
      const response = await api.get(`/decision/${id}`)
      return response.data
    },
    enabled: !!id,
  })

  if (isLoading) {
    return (
      <div className="min-h-screen page-bg py-8">
        <PageSkeleton what="the decision" />
      </div>
    )
  }

  if (error || !decision) {
    const err = error as { response?: { data?: { detail?: string } }; message?: string } | null
    const errorMessage =
      err?.response?.data?.detail || err?.message || 'Unable to load decision details'
    return (
      <div className="min-h-screen page-bg py-8">
        <div className="max-w-4xl mx-auto px-4">
          <div className="bg-red-50 border border-red-200 rounded-lg p-8 text-center">
            <div className="text-red-600 text-5xl mb-4">⚠️</div>
            <h3 className="text-lg font-semibold text-red-900 mb-2">Decision not found</h3>
            <p className="text-red-700 mb-4">{errorMessage}</p>
            <Link
              to="/search"
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
            >
              <ArrowLeftIcon className="h-5 w-5" />
              Back to Search
            </Link>
          </div>
        </div>
      </div>
    )
  }

  const location = [decision.jurisdiction_name, decision.state].filter(Boolean).join(', ')
  const voteEntries = decision.vote_tally
    ? Object.entries(decision.vote_tally).filter(([, v]) => typeof v === 'number')
    : []
  // Unanimous = there was support and zero recorded opposition. Used to label the
  // competing-views card honestly (never claim "Unanimous" without vote backing).
  const yesVotes = voteEntries
    .filter(([k]) => /\b(yes|aye|for|favou?r)/i.test(k))
    .reduce((s, [, v]) => s + v, 0)
  const noVotes = voteEntries
    .filter(([k]) => /\b(no|nay|against|oppose)/i.test(k))
    .reduce((s, [, v]) => s + v, 0)
  const unanimousVote = yesVotes > 0 && noVotes === 0
  // Discussion-only items say "What was discussed", not "The decision".
  const noAction = isNoActionOutcome(decision.outcome)
  const decisionLabel = noAction ? 'What was discussed' : 'The decision'
  const takeaways = withoutDecisionText(decision.smart_brevity, decision.decision_statement)
  const whatsNextAsOf = decision.meeting_date
    ? formatDateOnly(decision.meeting_date, { month: 'long', day: 'numeric', year: 'numeric' })
    : null
  const videoCaption = [
    decision.meeting_name,
    decision.meeting_date ? formatDateOnly(decision.meeting_date) : null,
  ]
    .filter(Boolean)
    .join(' · ')

  // What the recording is searched for: the Watch button and the full player below both start at this item.
  const itemText = [decision.headline, decision.decision_statement].filter(Boolean).join('. ') || undefined

  return (
    <MeetingVideoProvider videoId={decision.meeting_video_id} caption={videoCaption || undefined} itemText={itemText}>
    <DocumentViewerProvider>
    <div className="min-h-screen page-bg pb-8 pt-3 sm:pt-8" style={CV_FONT}>
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Back Button — returns to wherever the user came from */}
        <div className="mb-3 sm:mb-6">
          <button
            type="button"
            onClick={goBack}
            className="inline-flex items-center gap-2 text-[14px] font-medium text-[#1a6b6b] transition-colors hover:text-[#0f2b2b]"
          >
            <ArrowLeftIcon className="h-4 w-4" />
            Back
          </button>
        </div>

        {/* Header — editorial hero on the page background (status chips → serif
            headline → location · body · date · watch), matching the spec. */}
        <header className="mb-4 sm:mb-6">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            {decision.primary_theme && (
              <span className="rounded-full bg-[#1d6b5f] px-3 py-1 font-mono text-[11px] font-semibold text-white">
                {decision.primary_theme}
              </span>
            )}
            <span
              data-testid="outcome-chip"
              className={`rounded-full border px-3 py-1 font-mono text-[11px] font-semibold ${outcomePill(
                decision.outcome,
              )}`}
            >
              {outcomeChipLabel(decision.outcome)}
            </span>
          </div>
          <h1
            className={`${headlinePhoneSize(decision.headline)} font-semibold leading-tight tracking-tight text-[#0f2b2b] sm:text-[2.2rem]`}
            style={CV_SERIF}
          >
            {decision.headline || 'Untitled Decision'}
          </h1>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[13.5px] text-[#56635e]">
            {location && (
              <span className="flex items-center gap-1.5">
                <MapPinIcon className="h-4 w-4 text-[#4f6f6f]" />
                {location}
              </span>
            )}
            {decision.meeting_name && (
              <span className="flex items-center gap-1.5">
                <UsersIcon className="h-4 w-4 text-[#4f6f6f]" />
                {decision.meeting_name}
              </span>
            )}
            {decision.meeting_date && (
              <span className="flex items-center gap-1.5">
                <CalendarIcon className="h-4 w-4 text-[#4f6f6f]" />
                {formatDateOnly(decision.meeting_date)}
              </span>
            )}
            {decision.meeting_type && (
              <span className="flex items-center gap-1.5" data-testid="meeting-type">
                {decision.meeting_type}
              </span>
            )}
            <WatchRecordingLink />
          </div>
        </header>

        {/* The decision comes first (#5365), once, before our own notes and the AI's longer summary. */}
        {decision.decision_statement && (
          <DecisionBlock statement={decision.decision_statement} label={decisionLabel} />
        )}

        {/* The notes about the page. They stay above Key Takeaways, so the AI note is still read before the AI sections. */}
        <div className="mb-6" data-testid="decision-notes">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13.5px] text-[#56635e]">
            <MeetingDocuments decision={decision} />
          </div>
          <AiNote decision={decision} />
          <NeutralLineNote className="mt-2 text-sm text-[#56635e]" />
        </div>

        {/* Deferral accountability: a delay is a decision — call it out up front. */}
        {isDeferralOutcome(decision.outcome) && <DeferralNotice outcome={decision.outcome} />}

        {/* Cross-meeting lifecycle: the same item tracked across meetings (only
            renders when it appears in 2+). */}
        {id && <DecisionThread id={id} />}

        {/* Key Takeaways (smart_brevity), without the decision text the reader has just read. */}
        {!isEmpty(takeaways) && (
          <Section title="Key Takeaways" icon={<SparklesIcon className="h-5 w-5 text-[#1d6b5f]" />}>
            <SmartBrevityBody sb={takeaways} asOf={whatsNextAsOf} />
          </Section>
        )}

        {/* Vote result (visual) */}
        {voteEntries.length > 0 && (
          <VoteResult votes={voteEntries as [string, number][]} />
        )}

        {/* Frame analysis: where the sides disagreed (renders its own card) */}
        {!isEmpty(decision.competing_views) && (
          <CompetingViews
            data={decision.competing_views}
            unanimous={unanimousVote}
            deferred={isDeferralOutcome(decision.outcome)}
            outcome={decision.outcome}
            yes={yesVotes}
            no={noVotes}
          />
        )}

        {/* Public comment by stance (#854): one diverging bar, or "No public comment recorded" */}
        <DecisionPublicComment id={decision.event_decision_id} place={location || undefined} stateCode={decision.state_code} />

        {/* Official record — parsed agenda/minutes (item numbers, motions, votes) */}
        <MeetingRecordCard record={decision.meeting_record} />

        {/* Human Element — named voices with avatars + room sentiment */}
        {!isEmpty(decision.human_element) && <HumanElement data={decision.human_element} />}

        {/* State bills named at this decision's meeting (#1072) */}
        {decision.meeting_video_id && (
          <BillsMentioned
            endpoint={`/meetings/${encodeURIComponent(decision.meeting_video_id)}/bills`}
            title="Bills mentioned at this meeting"
          />
        )}

        {/* Related decisions — shared theme / body */}
        <RelatedDecisions id={decision.event_decision_id} />

        {/* Watch & verify — full recording + transcript, collapsed */}
        {decision.meeting_video_id && (
          <WatchAndVerify
            videoId={decision.meeting_video_id}
            caption={videoCaption || undefined}
            targetText={itemText}
          />
        )}

        {/* #4210: contact an official of the place. The decision response has no jurisdiction_id, so no follow-place. */}
        <RecordActions
          kind="decision"
          placeName={decision.jurisdiction_name}
          jurisdictionType={decision.jurisdiction_type}
          stateCode={decision.state_code}
          city={decision.city}
        />

      </div>
    </div>
    </DocumentViewerProvider>
    </MeetingVideoProvider>
  )
}

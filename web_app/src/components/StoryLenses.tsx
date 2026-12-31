import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronRightIcon, ChevronLeftIcon, BookmarkIcon } from '@heroicons/react/24/outline'
import { BookmarkIcon as BookmarkSolidIcon } from '@heroicons/react/24/solid'
import { type HeadlineDecision } from './HeadlineSummary'
import { outcomeLabel } from '../utils/decisionOutcome'
import MeetingThumbnail from './MeetingThumbnail'
import StoryPicture, { PictureNote } from './StoryPicture'
import { pickDistinctPicture, storyPicture, type StoryPictureName } from '../utils/storyPictures'
import { inferThumbnailKind, type ThumbnailKind } from '../lib/youtubeThumbnail'
import { type Speaker, parseSpeaker } from '../lib/speakers'
import { highlightSnippet } from '../lib/highlight'
import { PLAIN_NAMES } from '../utils/plainNames'
import { cardEntry, useSavedDecisions } from '../lib/savedDecisions'
import { pressSave } from './SaveDecisionButton'

// The story cards and their carousel, shared by Search, Browse Topics, the decision lists and the place page. The
// personalized "near you" feed that used to be this file's main component was on no page any more and was removed (#4211).

const SERIF = { fontFamily: "'Newsreader', Georgia, 'Times New Roman', serif" } as const

type Tone = 'plain' | 'green' | 'amber' | 'red' | 'blue' | 'purple'
const TONES: Record<Tone, { bg: string; fg: string }> = {
  plain: { bg: '#f3f7f6', fg: '#56635e' },
  green: { bg: '#e7f2ef', fg: '#1d6b5f' },
  amber: { bg: '#fbf3e2', fg: '#7a5410' },
  red: { bg: '#fdeeeb', fg: '#c0432a' },
  blue: { bg: '#eaf1f8', fg: '#2f6fb0' },
  purple: { bg: '#efebfb', fg: '#5a4bc0' },
}

export interface Lens {
  id: string
  em: string
  label: string
  desc: string
  clr: string
  /** Advisory shown above the grid (the `flags` lens). */
  note?: string
}

export const LENSES: Lens[] = [
  { id: 'contested', em: '\u{2696}\u{FE0F}', label: PLAIN_NAMES.disputed, desc: 'Split votes and differing views raised', clr: '#475569' },
  { id: 'money', em: '\u{1F4B2}', label: PLAIN_NAMES.spending, desc: 'Contracts, spending, and big budgets', clr: '#2a8576' },
  {
    id: 'flags',
    em: '\u{1F50E}',
    label: PLAIN_NAMES.closerLook,
    desc: 'Where the official minutes and our AI summary of the recording record different details.',
    clr: '#7a5cd0',
    note:
      'A difference between the minutes and our AI summary, not a finding about anyone.',
  },
  { id: 'soon', em: '⚡', label: 'Moving Fast', desc: 'Urgent items and rushed decisions', clr: '#d57a1e' },
  { id: 'next', em: '\u{1F4C5}', label: 'Watch Next', desc: 'Upcoming votes to keep on your radar', clr: '#2f6fb0' },
]

// The Contested lens descriptor — the editorial angle decision cards render under
// in the flat browse list (DecisionCardList). Exported so the shared card carries
// the same flame badge + accent as the homepage Contested carousel.
export const CONTESTED_LENS: Lens = LENSES[0]

// A decision card in a list not sorted by disputed (topic, cause, question and meeting lists open on Recent, #4567):
// a plain badge, so a unanimous vote is never tagged "Disputed decisions".
export const DECISION_LENS: Lens = { id: 'decision', em: '\u{1F3DB}\u{FE0F}', label: 'Decision', desc: 'A decision from a public meeting', clr: '#57534e' }

// The Transcript lens descriptor — used by Search to render meeting-transcript
// passages as the same rich preview tile (YouTube still + place/date) the
// homepage and Browse Topics use, with a cyan "Transcript" badge that matches
// the Transcripts tab header. Not part of the LENSES carousel set.
// News story tile (#1941): a local-government headline from public.news_story, linking out to the publisher.
export const NEWS_LENS: Lens = {
  id: 'news',
  em: '\u{1F4F0}',
  label: 'News',
  desc: 'A news story about a local government',
  clr: '#be123c',
}

export const TRANSCRIPT_LENS: Lens = {
  id: 'transcript',
  em: '\u{1F4C4}',
  label: 'Transcript',
  desc: 'A passage from a meeting recording',
  clr: '#0891b2',
}

interface Stat {
  v: string
  l: string
  tone?: Tone
}

function rel(d: number): string {
  if (d === 0) return 'today'
  const fut = d > 0
  const a = Math.abs(d)
  let t: string
  if (a < 1) {
    t = 'today'
    return t
  } else if (a < 2) {
    t = '1 day'
  } else if (a < 7) {
    t = `${a} days`
  } else if (a < 31) {
    const w = Math.round(a / 7)
    t = `${w} ${w === 1 ? 'week' : 'weeks'}`
  } else if (a < 365) {
    const m = Math.round(a / 30)
    t = `${m} ${m === 1 ? 'month' : 'months'}`
  } else {
    const y = Math.round(a / 365)
    t = `${y} ${y === 1 ? 'year' : 'years'}`
  }
  return fut ? `in ${t}` : `${t} ago`
}

// ---- /api/lenses response shape ----
export interface ApiStat {
  value: string
  label: string
  tone?: Tone
}
export interface ApiCard {
  /** The meeting's own recorded key decision; absent ⇒ no preview. */
  decisions?: HeadlineDecision[]
  headline: string
  stats: ApiStat[]
  jurisdiction: string
  date?: string
  badge?: string
  url?: string
  state_code?: string
  state?: string
  /** Bare YouTube id of the decision's meeting recording; null/absent when
   *  the decision has no recording. Drives the optional card thumbnail. */
  video_id?: string | null
  /** Raw AI speaker slugs (e.g. "jane_doe_resident_clayton_01031") for the
   *  decision's testimony. Omitted/empty when none — never fabricated. Parsed
   *  client-side into the compact "Voices" attribution row on the card. */
  speakers?: string[]
  /** Match-evidence snippet: the matched passage of the decision text with the
   *  matched terms wrapped in <mark>…</mark> (server-side ts_headline). Present
   *  only when a content filter (topic/cause) produced the card; rendered under
   *  the title via highlightSnippet so the user sees WHY it matched the pill. */
  description?: string | null
  /** What `description` matched (e.g. a curated topic name); shown as a small
   *  "Mentions …" caption above the passage. */
  description_label?: string | null
  /** Status pill shown on the card (e.g. "Not yet analyzed"). Separate from
   *  `badge`, which the lens API sets to the lens name and the card never shows. */
  status?: string | null
  /** Meeting type label (e.g. "City Council"); absent when the stored type is blank/UNKNOWN. */
  meeting_type?: string | null
  /** The record's own words for the result ("Approved with conditions"); absent when the query has none (#5595). */
  outcome?: string | null
}

// Normalized card the grid renders, from either live API or demo fallback.
export interface RenderCard {
  decisions?: HeadlineDecision[]
  h: string
  stats: Stat[]
  juris: string
  when: string
  url?: string
  stateCode?: string
  /** Bare YouTube id for the optional card thumbnail (undefined when none). */
  videoId?: string
  /** ISO yyyy-mm-dd date, shown on the "no video preview" cover. */
  date?: string
  /** Icon family for the "no video preview" cover (from the card's own text). */
  kind?: ThumbnailKind
  /** Optional matched-passage excerpt (e.g. a highlighted transcript snippet).
   *  Rendered under the title, clamped to a few lines. Pre-built React nodes so
   *  callers can pass <mark>-highlighted segments without dangerouslySetInnerHTML. */
  excerpt?: React.ReactNode
  /** What the excerpt matched, shown as a "Mentions …" caption above it. */
  excerptLabel?: string
  /** AI headline block (#1846): label, summary, decisions. Rendered after the excerpt, never instead of it. */
  headline?: React.ReactNode
  /** Small status pill next to the lens pill (e.g. "Not yet analyzed"). */
  badge?: string
  /** Parsed speakers/voices who testified on this decision. When non-empty, the
   *  card shows a compact "Voices" attribution row (overlapping initial avatars +
   *  names). Undefined/empty ⇒ the row doesn't render (never invent a speaker). */
  speakers?: Speaker[]
  /** Meeting type label shown next to the date; undefined ⇒ omitted (never guessed). */
  meetingType?: string
  /** One of our subject pictures, for a card in a row with no recording (#5824), so it isn't a blank card between pictures. */
  picture?: StoryPictureName
}

/** Gives each card with no recording a subject picture by its title, with no picture twice in the row (#5824). */
export function withPictures(cards: RenderCard[]): RenderCard[] {
  const used = new Set<StoryPictureName>()
  return cards.map((c) => {
    if (c.videoId) return c
    const picture = pickDistinctPicture(storyPicture({ title: c.h, source_kind: 'meeting', subject: null }), used)
    used.add(picture)
    return { ...c, picture }
  })
}

// Census place names carry a *lowercase* generic type suffix ("Douglas city",
// "Winthrop Town city", "Garden City city"). Strip a trailing lowercase type
// word so cards read "Winthrop Town" / "Garden City", while leaving a
// capitalized proper noun that is part of the name intact ("Phenix City",
// "Kansas City" — the "City" there is uppercase, so it never matches).
const PLACE_TYPE_SUFFIX = /\s+(city|town|village|borough|township|municipality|cdp)\s*$/
function cleanJuris(name: string): string {
  return name.replace(PLACE_TYPE_SUFFIX, '').trim() || name
}

// Relative-time label from an ISO yyyy-mm-dd date (reuses rel()'s wording).
function relFromDate(dateStr?: string): string {
  if (!dateStr) return ''
  const then = new Date(`${dateStr}T00:00:00`)
  if (Number.isNaN(then.getTime())) return ''
  const days = Math.round((then.getTime() - Date.now()) / 86_400_000)
  return rel(days)
}

// ---------------------------------------------------------------------------
// Story card — shared by the desktop reflow grid and the mobile swipe carousel.
// ---------------------------------------------------------------------------
interface StoryCardProps {
  card: RenderCard
  lens: Lens
  saved: boolean
  onToggleSave: () => void
  onOpen: () => void
}

export function StoryCard({ card: c, lens, saved, onToggleSave, onOpen }: StoryCardProps) {
  const clickable = !!c.url
  return (
    <article
      {...(clickable
        ? {
            role: 'link',
            tabIndex: 0,
            onClick: onOpen,
            onKeyDown: (e: React.KeyboardEvent) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                onOpen()
              }
            },
          }
        : {})}
      className={`group relative flex h-full flex-col overflow-hidden rounded-2xl border bg-white transition-all ${
        saved
          ? 'border-[#1d6b5f] shadow-[0_0_0_1.5px_#1d6b5f,0_8px_24px_rgba(20,40,35,.08)]'
          : 'border-[#e1ebe7] shadow-[0_1px_2px_rgba(20,40,35,.04),0_8px_24px_rgba(20,40,35,.06)]'
      } ${
        clickable
          ? 'cursor-pointer hover:-translate-y-0.5 hover:border-[#cfe0db] hover:shadow-[0_2px_4px_rgba(20,40,35,.06),0_14px_32px_rgba(20,40,35,.10)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1a6b6b]/40'
          : ''
      }`}
    >
      {/* Optional meeting-video still — only when the decision has a recording.
          Sits above the accent bar at the very top; the article's
          overflow-hidden + rounded-2xl clips its top corners (no double-round).
          Renders nothing when there's no video, so cards without a recording
          look exactly as before. */}
      {c.videoId && (
        <MeetingThumbnail
          videoId={c.videoId}
          alt={c.h}
          place={
            c.stateCode && !new RegExp(`,\\s*${c.stateCode}$`).test(c.juris)
              ? [c.juris, c.stateCode].filter(Boolean).join(', ')
              : c.juris
          }
          date={c.date || c.when}
          kind={c.kind ?? inferThumbnailKind(c.h, 'decision')}
          accent={lens.clr}
        />
      )}
      {!c.videoId && c.picture && (
        <StoryPicture name={c.picture} sizes="340px" className="w-full" />
      )}
      <span className="h-1 w-full" style={{ background: lens.clr }} aria-hidden />
      <div className="flex flex-1 flex-col p-[18px]">
        <div className="mb-2.5 flex items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11.5px] font-bold tracking-wide"
              // The lens colour, darkened for text so the pill meets WCAG AA contrast (#1146).
              style={{ color: `color-mix(in srgb, ${lens.clr} 70%, #000)`, background: `color-mix(in srgb, ${lens.clr} 12%, #fff)` }}
            >
              <span className="text-[12px] leading-none">{lens.em}</span>
              {lens.label}
            </span>
            {lens.id === 'flags' && (
              <span className="inline-flex items-center rounded-full bg-[#efe7ff] px-2.5 py-1 text-[10.5px] font-semibold text-[#5d46a5]">
                Human review
              </span>
            )}
            {c.badge && (
              <span className="inline-flex items-center rounded-full bg-[#f5f5f4] px-2.5 py-1 text-[10.5px] font-semibold text-[#57534e]">
                {c.badge}
              </span>
            )}
          </div>
          <span className="shrink-0 text-[12px] text-[#5f6b66]">{c.when}</span>
        </div>

        <h3
          className="mb-3 text-[19px] font-semibold leading-tight tracking-tight text-[#0f2b2b] group-hover:underline"
          style={SERIF}
        >
          {c.h}
        </h3>

        {/* Optional matched-passage excerpt (transcript snippet). Clamped so a
            long passage never blows out the tile height in the grid. */}
        {c.excerpt && c.excerptLabel && (
          <p className="mb-1 truncate text-[11px] font-semibold text-[#5f6b66]">
            Mentions · {c.excerptLabel}
          </p>
        )}
        {c.excerpt && (
          <p className="mb-3 text-[13.5px] leading-snug text-[#56635e] line-clamp-3">
            {c.excerpt}
          </p>
        )}
        {c.headline && <div className="mb-3">{c.headline}</div>}

        {c.decisions?.map((d) => (
          <div key={d.headline} className="mb-3 rounded-xl border border-[#e1ebe7] bg-[#f8faf9] p-2.5" data-testid="card-decision">
            <p className="m-0 text-[11px] font-semibold text-[#1a6b6b]">Key decision</p>
            <p className="m-0 mt-0.5 line-clamp-3 text-[13.5px] font-medium leading-snug text-[#1c1917]">{d.headline}</p>
            {/* The record's own words for the outcome, as the town page shows them; none recorded ⇒ no chip. */}
            {outcomeLabel(d.outcome) && (
              <span className="mt-1.5 inline-flex rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                {outcomeLabel(d.outcome)}
              </span>
            )}
          </div>
        ))}

        <div className="mb-3 flex flex-wrap gap-2">
          {c.stats.map((s) => {
            const tone = TONES[s.tone || 'plain']
            return (
              <div key={s.l} className="rounded-lg px-2.5 py-1.5" style={{ background: tone.bg }}>
                <div className="text-[13.5px] font-bold leading-none" style={{ color: tone.fg }}>
                  {s.v}
                </div>
                <div className="mt-1 text-[10.5px] font-medium leading-none text-[#5f6b66]">{s.l}</div>
              </div>
            )
          })}
        </div>

        {/* Voices — speaker attribution. Only rendered when real speakers exist
            (never fabricated). Up to 3 overlapping initial avatars + a muted
            name label, with "+N" for the remainder. Clamped so it can't blow
            out tile height. */}
        {c.speakers && c.speakers.length > 0 && (
          <div className="mb-3 flex items-center gap-2 text-[12px] text-[#5f6b66]">
            <span className="flex shrink-0 items-center -space-x-1.5">
              {c.speakers.slice(0, 3).map((sp, i) => (
                <span
                  key={`${sp.name}-${i}`}
                  className="flex h-5 w-5 items-center justify-center rounded-full font-bold ring-1 ring-white"
                  style={{ background: sp.color.bg, color: sp.color.fg, fontSize: 8 }}
                  title={sp.role ? `${sp.name} — ${sp.role}` : sp.name}
                  aria-hidden
                >
                  {sp.initials}
                </span>
              ))}
            </span>
            <span className="truncate">
              {c.speakers.slice(0, 2).map((sp) => sp.name).join(', ')}
              {c.speakers.length > 2 && (
                <span className="text-[#4f6f6f]"> +{c.speakers.length - 2}</span>
              )}
            </span>
          </div>
        )}

        <div className="mt-auto flex items-center gap-2 border-t border-[#e1ebe7] pt-2.5 text-[12px] text-[#5f6b66]">
          <span className="font-semibold text-[#56635e]">{c.juris}</span>
          <span className="opacity-50">&middot;</span>
          <span>{c.when}</span>
          {c.meetingType ? (
            <>
              <span className="opacity-50">&middot;</span>
              <span data-testid="meeting-type">{c.meetingType}</span>
            </>
          ) : null}
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation()
              onToggleSave()
            }}
            className={`ml-auto grid min-h-6 min-w-6 place-items-center transition-colors ${saved ? 'text-[#1d6b5f]' : 'text-[#4f6f6f] hover:text-[#1a6b6b]'}`}
            aria-pressed={saved}
            aria-label={saved ? 'Saved — tap to remove' : 'Save story'}
            title={saved ? 'Saved' : 'Save story'}
          >
            {saved ? <BookmarkSolidIcon className="h-4 w-4" aria-hidden /> : <BookmarkIcon className="h-4 w-4" aria-hidden />}
          </button>
        </div>
      </div>
    </article>
  )
}

// ---------------------------------------------------------------------------
// Swipe carousel (mobile) — pattern #1 from the responsive-tiles demo.
// A scroll-snap flex rail whose cards sit at 84% width so the next one peeks,
// inviting a thumb-swipe. An IntersectionObserver drives the position dots and
// the (desktop/keyboard) prev/next arrows.
// ---------------------------------------------------------------------------
interface StoryCarouselProps {
  cards: RenderCard[]
  lens: Lens
  savedKeys: Set<string>
  onToggleSave: (key: string) => void
  onOpen: (card: RenderCard) => void
  cardKey: (card: RenderCard, i: number) => string
}

function StoryCarousel({ cards, lens, savedKeys, onToggleSave, onOpen, cardKey }: StoryCarouselProps) {
  const railRef = useRef<HTMLDivElement>(null)
  const [activeIdx, setActiveIdx] = useState(0)
  // Whether the rail can still scroll further left/right — drives the arrow
  // disabled state. Position-based, not activeIdx-based, so it's reliable on
  // desktop where several cards are visible at once.
  const [edges, setEdges] = useState({ left: false, right: false })

  const updateEdges = useCallback(() => {
    const rail = railRef.current
    if (!rail) return
    setEdges({
      left: rail.scrollLeft > 4,
      right: rail.scrollLeft < rail.scrollWidth - rail.clientWidth - 4,
    })
  }, [])

  useEffect(() => {
    const rail = railRef.current
    if (!rail) return
    updateEdges()
    const items = Array.from(rail.children) as HTMLElement[]
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            const i = items.indexOf(e.target as HTMLElement)
            if (i >= 0) setActiveIdx(i)
          }
        })
      },
      { root: rail, threshold: 0.6 },
    )
    items.forEach((it) => io.observe(it))
    return () => io.disconnect()
    // Re-observe whenever the card set changes (lens/window switch).
  }, [cards, updateEdges])

  // Step one card-width in either direction, based on the rail's actual scroll
  // position (independent of the IO-tracked activeIdx, which is ambiguous when
  // multiple cards are visible).
  const step = (dir: number) => {
    const rail = railRef.current
    if (!rail) return
    const first = rail.children[0] as HTMLElement | undefined
    const cardW = first ? first.getBoundingClientRect().width + 16 /* gap-4 */ : rail.clientWidth * 0.86
    rail.scrollBy({ left: dir * cardW, behavior: 'smooth' })
  }

  // Scroll the rail itself (NOT scrollIntoView, which bubbles to ancestor
  // scrollers and can move the whole page or no-op on desktop where several
  // cards are visible at once). Aligning the target's layout offset to the
  // rail's left edge works regardless of which card the IO marked active.
  const scrollTo = (i: number) => {
    const rail = railRef.current
    if (!rail) return
    const clamped = Math.max(0, Math.min(cards.length - 1, i))
    const target = rail.children[clamped] as HTMLElement | undefined
    if (!target) return
    rail.scrollTo({ left: target.offsetLeft - rail.offsetLeft, behavior: 'smooth' })
  }

  return (
    <div className="relative min-w-0 max-w-full overflow-x-clip">
      <button
        type="button"
        onClick={() => step(-1)}
        disabled={!edges.left}
        aria-label="Previous story"
        className="absolute -left-2 top-[42%] z-10 hidden h-9 w-9 items-center justify-center rounded-full border border-[#e1ebe7] bg-white text-[#56635e] shadow-[0_1px_2px_rgba(20,40,35,.05),0_10px_26px_rgba(20,40,35,.07)] transition-colors hover:border-[#1a6b6b] hover:text-[#1a6b6b] disabled:pointer-events-none disabled:opacity-30 sm:flex"
      >
        <ChevronLeftIcon className="h-5 w-5" aria-hidden />
      </button>
      <button
        type="button"
        onClick={() => step(1)}
        disabled={!edges.right}
        aria-label="Next story"
        className="absolute -right-2 top-[42%] z-10 hidden h-9 w-9 items-center justify-center rounded-full border border-[#e1ebe7] bg-white text-[#56635e] shadow-[0_1px_2px_rgba(20,40,35,.05),0_10px_26px_rgba(20,40,35,.07)] transition-colors hover:border-[#1a6b6b] hover:text-[#1a6b6b] disabled:pointer-events-none disabled:opacity-30 sm:flex"
      >
        <ChevronRightIcon className="h-5 w-5" aria-hidden />
      </button>

      <div
        ref={railRef}
        onScroll={updateEdges}
        className="mx-0 flex snap-x snap-mandatory gap-4 overflow-x-auto px-1 pb-2 sm:-mx-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {cards.map((c, i) => {
          const key = cardKey(c, i)
          return (
            <div key={key} className="w-[84%] max-w-[340px] shrink-0 snap-start sm:w-[300px]">
              <StoryCard
                card={c}
                lens={lens}
                saved={savedKeys.has(key)}
                onToggleSave={() => onToggleSave(key)}
                onOpen={() => onOpen(c)}
              />
            </div>
          )
        })}
      </div>

      {/* They look like photos, so the row says which cards' pictures are not (#5824). */}
      {cards.some((c) => c.picture) && <PictureNote className="px-1" of="No-video card" />}

      {cards.length > 1 && (
        <div className="mt-1 flex justify-center">
          {/* Each dot sits in a 24px target (WCAG 2.2 target size, #1146); the visible dot is the inner span. */}
          {cards.map((c, i) => (
            <button
              key={cardKey(c, i)}
              type="button"
              onClick={() => scrollTo(i)}
              aria-label={`Go to story ${i + 1}`}
              aria-current={i === activeIdx ? 'true' : undefined}
              className="grid h-6 min-w-6 place-items-center rounded-full"
            >
              <span
                aria-hidden="true"
                className={`block h-[7px] rounded-full transition-all ${i === activeIdx ? 'w-5 bg-[#1d6b5f]' : 'w-[7px] bg-[#d6e4e0]'}`}
              />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// Normalize an API lens's cards into the grid's RenderCard shape, appending a
// ", ST" suffix to the jurisdiction only when the set spans >1 state or the view
// is unscoped (so a single-state local view stays clean). Computed per-lens so
// each stacked section disambiguates independently.
export function toRenderCards(apiCards: ApiCard[], unscoped: boolean): RenderCard[] {
  const base = apiCards.map((c) => ({
    h: c.headline,
    stats: c.stats.map((s) => ({ v: s.value, l: s.label, tone: s.tone })),
    juris: cleanJuris(c.jurisdiction),
    when: relFromDate(c.date),
    url: c.url,
    stateCode: c.state_code || undefined,
    videoId: c.video_id ?? undefined,
    date: c.date || undefined,
    // Glyph for the no-preview cover, from the card's own headline + matched
    // passage (tags stripped so "data <mark>center</mark>" still matches).
    kind: inferThumbnailKind(
      `${c.headline} ${(c.description ?? '').replace(/<\/?mark>/g, '')}`,
      'decision',
    ),
    // Raw speaker slugs → parsed Speakers; empty/absent ⇒ undefined so the
    // "Voices" row stays hidden (never fabricated).
    speakers: c.speakers && c.speakers.length > 0 ? c.speakers.map(parseSpeaker) : undefined,
    // Match-evidence: render the server's <mark>-highlighted snippet (React-
    // escaped, never dangerouslySetInnerHTML). Absent ⇒ undefined so plain
    // browse (no content filter) shows no excerpt rather than an empty line.
    excerpt: c.description ? highlightSnippet(c.description) : undefined,
    excerptLabel: c.description && c.description_label ? c.description_label : undefined,
    badge: c.status || undefined,
    meetingType: c.meeting_type || undefined,
    decisions: c.decisions,
  }))
  const distinctStates = new Set(base.map((c) => c.stateCode).filter(Boolean))
  const showState = unscoped || distinctStates.size > 1
  return base.map((c) =>
    showState && c.stateCode && !new RegExp(`,\\s*${c.stateCode}$`).test(c.juris)
      ? { ...c, juris: `${c.juris}, ${c.stateCode}` }
      : c,
  )
}

// ---------------------------------------------------------------------------
// LensCarousel — a self-contained, drop-in swipe carousel for ONE lens's real
// cards. For callers (e.g. HomeV9's stacked lens sections) that want the
// card-styled carousel — stat chips, accent bar, save bookmark, position dots —
// without the full StoryLenses strip/feed shell. Owns its own session-local
// "saved" state and navigates to the card's record on open. Renders nothing when
// there are no cards, so the caller keeps ownership of the empty/placeholder state.
// ---------------------------------------------------------------------------
export interface LensCarouselLens {
  id: string
  /** Emoji marker shown on the card badge. */
  em: string
  /** Lens name shown on the card badge. */
  label: string
  /** Accent colour for the badge + top bar. */
  clr: string
  desc?: string
}

export function LensCarousel({
  cards,
  lens,
  unscoped = false,
}: {
  cards: ApiCard[]
  lens: LensCarouselLens
  /** Append ", ST" to jurisdictions — for national / multi-state views. */
  unscoped?: boolean
}) {
  const navigate = useNavigate()
  const [savedKeys, setSavedKeys] = useState<Set<string>>(() => new Set())
  const toggleSave = (key: string) =>
    setSavedKeys((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  // A card for one of our decision pages is saved on this device, in the list Reels and the Home cards share (#5475).
  // Any other card keeps its star for this visit only.
  const savedDecisions = useSavedDecisions()
  const rendered = useMemo(() => withPictures(toRenderCards(cards, unscoped)), [cards, unscoped])
  const cardKey = (c: RenderCard, i: number) => c.url || `${lens.id}-${c.h}-${c.juris}-${i}`
  if (rendered.length === 0) return null
  const shownSaved = new Set(savedKeys)
  rendered.forEach((c, i) => {
    const entry = cardEntry(c)
    if (entry && savedDecisions.some((d) => d.id === entry.id)) shownSaved.add(cardKey(c, i))
  })
  const toggle = (key: string) => {
    const card = rendered.find((c, i) => cardKey(c, i) === key)
    const entry = card ? cardEntry(card) : null
    if (entry) pressSave(entry)
    else toggleSave(key)
  }
  return (
    <StoryCarousel
      cards={rendered}
      lens={{ desc: '', ...lens }}
      savedKeys={shownSaved}
      onToggleSave={toggle}
      onOpen={(c) => {
        if (!c.url) return
        // An external link (e.g. a not-yet-analyzed meeting's recording) opens in
        // a new tab; in-app routes navigate as before.
        if (/^https?:\/\//.test(c.url)) window.open(c.url, '_blank', 'noopener,noreferrer')
        else navigate(c.url)
      }}
      cardKey={cardKey}
    />
  )
}

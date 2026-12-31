// What's New, Contested and Raised Eyebrows for one place (#4204). Moved from HomeV9.tsx, which renders the same component.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { LensCarousel } from '../StoryLenses'
import MeetingThumbnail from '../MeetingThumbnail'
import PanelSkeleton from '../loading/PanelSkeleton'
import { inferThumbnailKind } from '../../lib/youtubeThumbnail'
import { type MeetingCard } from '../../api/meetings'
import { NOT_ANALYZED, agendaLine, isPlatformMeeting, meetingHref, meetingToCard, platformSourceNote, platformTitle } from '../../utils/whatsNewCard'
import AgendaItems from './AgendaItems'
import { SUMMARY_LABEL, SUMMARY_TOOLTIP, pickHeadline } from '../HeadlineSummary'
import { highlightSnippet } from '../../lib/highlight'
import { cardState, widenedNote } from '../../utils/homeWindow'
import { lensRuleLine } from '../../utils/lensRule'
import { WHEN, type LensCard, type MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { formatRelativeDate } from '../../utils/relativeDate'
import { PLAIN_NAMES } from '../../utils/plainNames'

const TEAL = '#0f766e'
const TEAL_DARK = '#115e59'
const INK = '#1c1917'

// The clamps the cards use; the home page defines the same two under `.v9`.
const CLAMPS = `
.meeting-highlights .clamp2 { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.meeting-highlights .clamp3 { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.meeting-highlights .hide-scroll::-webkit-scrollbar { display: none; }
.meeting-highlights .hide-scroll { scrollbar-width: none; }
`

// Per-lens editorial styling, keyed by the API's lens id. Labels/descriptions
// are UI copy; the cards & counts under them are real.
const SIGNAL_META: Record<
  string,
  { name: string; icon: string; color: string; bg: string; desc: string }
> = {
  contested: { name: PLAIN_NAMES.disputed, icon: '⚖️', color: '#334155', bg: '#f1f5f9', desc: 'Split votes and differing views raised by officials or residents' },
  money: { name: PLAIN_NAMES.spending, icon: '💵', color: '#047857', bg: '#ecfdf5', desc: 'Contracts, grants, and budget changes pulled from the record' },
  flags: { name: PLAIN_NAMES.closerLook, icon: '🔎', color: '#7c3aed', bg: '#f5f3ff', desc: 'Where the official minutes and our AI summary of the recording record different details.' },
  soon: { name: 'Moving Fast', icon: '⚡', color: '#b45309', bg: '#fffbeb', desc: 'Items moving quicker than the usual process' },
  next: { name: 'Watch Next', icon: '👀', color: '#1d4ed8', bg: '#eff6ff', desc: 'Upcoming votes worth keeping on your radar' },
}

function Chip({
  active,
  children,
  onClick,
  style,
}: {
  active?: boolean
  children: React.ReactNode
  onClick?: () => void
  style?: React.CSSProperties
}) {
  return (
    <button
      onClick={onClick}
      className="font-body"
      style={{
        padding: '8px 16px',
        borderRadius: 999,
        border: `1px solid ${active ? TEAL : '#d6d3d1'}`,
        background: active ? TEAL : '#fff',
        color: active ? '#fff' : '#1c1917',
        boxShadow: active ? 'none' : '0 1px 2px rgba(28,25,23,0.05)',
        fontSize: 14.5,
        fontWeight: 600,
        cursor: 'pointer',
        whiteSpace: 'nowrap',
        transition: 'all 120ms ease',
        ...style,
      }}
    >
      {children}
    </button>
  )
}

/** The one time-window control the sections share. */
export function WhenSelector({ data }: { data: MeetingHighlightsData }) {
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', marginLeft: 'auto' }}>
      {WHEN.map((w) => (
        <Chip key={w.label} active={!!data.lensesData && data.when.window === w.window} onClick={() => data.setWhen(w)}>
          {w.label}
        </Chip>
      ))}
    </div>
  )
}

/** The latest meetings as a grid: shown when neither lens has a card, so the place isn't two empty boxes. */
function RecentMeetingsGrid({ data, placeLabel }: { data: MeetingHighlightsData; placeLabel: string }) {
  const navigate = useNavigate()
  const { recentMeetings } = data
  const fmtMeetingDate = (iso: string | null): string => (iso ? formatRelativeDate(iso) : '')
  return (
    <section style={{ marginTop: 30 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <div style={{ width: 44, height: 44, borderRadius: 12, background: '#eff6ff', display: 'grid', placeItems: 'center', fontSize: 21 }}>
          🗓️
        </div>
        <div style={{ flex: 1, minWidth: 200 }}>
          <h2 className="font-display" style={{ fontSize: 22, fontWeight: 700, margin: 0, color: '#2563eb' }}>
            Recent meetings
          </h2>
          <div style={{ fontSize: 14, color: '#78716c' }}>The latest meetings, analyzed or not yet · 📍 {placeLabel}</div>
        </div>
        <WhenSelector data={data} />
      </div>

      <div style={{ marginTop: 16, display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 14 }}>
        {recentMeetings.map((m) => {
          const place = [m.city || m.jurisdiction || '', m.state_code].filter(Boolean).join(', ')
          const date = fmtMeetingDate(m.date)
          const analyzed = m.analyzed !== false
          // #4605: a meeting read from a meeting platform says which records it links to, never "not yet analyzed".
          const platform = isPlatformMeeting(m)
          // #2095: a light AI summary fills in where there is no full analysis.
          const light = analyzed || platform ? null : pickHeadline(false, m)
          const href = meetingHref(m)
          const open = () => {
            if (!href) return
            if (/^https?:\/\//.test(href)) window.open(href, '_blank', 'noopener,noreferrer')
            else navigate(href, { state: { fromHome: true } })
          }
          return (
            <button
              key={m.meeting_id ?? (m.platform_meeting_id ? `platform-${m.platform_meeting_id}` : `video-${m.video_id}`)}
              onClick={open}
              style={{ display: 'flex', flexDirection: 'column', textAlign: 'left', background: '#fff', border: '1px solid #e7e5e4', borderRadius: 14, padding: 0, overflow: 'hidden', cursor: 'pointer', fontFamily: 'inherit' }}
            >
              {m.video_id && (
                <MeetingThumbnail
                  videoId={m.video_id}
                  alt={m.title ?? undefined}
                  place={place}
                  date={m.date}
                  kind={inferThumbnailKind(m.title)}
                />
              )}
              <div style={{ padding: '14px 16px' }}>
                {!analyzed && (
                  <span title={light ? SUMMARY_TOOLTIP : undefined} style={{ display: 'inline-block', marginBottom: 6, fontSize: 10.5, fontWeight: 600, letterSpacing: '0.01em', color: '#57534e', background: '#f5f5f4', borderRadius: 999, padding: '2px 9px' }}>
                    {platform ? m.record_label || 'Meeting records' : light ? SUMMARY_LABEL : NOT_ANALYZED}
                  </span>
                )}
                <div className="clamp2" style={{ fontSize: 15, fontWeight: 700, color: INK, lineHeight: 1.3 }}>
                  {light ? light.title : platform ? platformTitle(m) : m.title || 'Untitled meeting'}
                </div>
                {platform && <AgendaItems items={m.agenda_items} />}
                {platform && !agendaLine(m) && platformSourceNote(m) && (
                  <div style={{ marginTop: 6, fontSize: 12.5, color: '#57534e' }}>{platformSourceNote(m)}</div>
                )}
                {light && (
                  <div className="clamp3" style={{ marginTop: 6, fontSize: 13, color: '#44403c', lineHeight: 1.4 }}>
                    {light.summary}
                  </div>
                )}
                <div style={{ marginTop: 6, fontSize: 12.5, color: '#78716c', display: 'flex', flexWrap: 'wrap', gap: '2px 10px' }}>
                  {place && <span>📍 {place}</span>}
                  {date && <span>{date}</span>}
                </div>
                {!analyzed && !light && m.evidence && (
                  <div style={{ marginTop: 8 }}>
                    {m.evidence_label && (
                      <div style={{ fontSize: 11, fontWeight: 600, letterSpacing: '0.01em', color: '#5f6b66' }}>
                        Mentions · {m.evidence_label}
                      </div>
                    )}
                    <div className="clamp2" style={{ marginTop: 2, fontSize: 13, color: '#56635e', lineHeight: 1.35 }}>
                      {highlightSnippet(m.evidence)}
                    </div>
                  </div>
                )}
                {analyzed && m.decision_count > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <span style={{ display: 'inline-block', fontSize: 11.5, fontWeight: 600, color: TEAL_DARK, background: '#ecfdf5', borderRadius: 999, padding: '2px 9px' }}>
                      {m.decision_count} {m.decision_count === 1 ? 'decision' : 'decisions'}
                    </span>
                  </div>
                )}
              </div>
            </button>
          )
        })}
      </div>
    </section>
  )
}

/** One lens (Disputed decisions, or Minutes compared with our video summary) with its loading, error and empty states. */
function LensSection({ id, data, placeLabel, national, withSelector }: {
  id: 'contested' | 'flags'
  data: MeetingHighlightsData
  placeLabel: string
  national: boolean
  withSelector: boolean
}) {
  const { lensesData, lensesPending, lensesError, refetchLenses } = data
  const meta = SIGNAL_META[id]
  const cards = lensCards(data, id)
  const lensState = cardState({ isPending: lensesPending, isError: lensesError, hasData: !!lensesData, empty: cards.length === 0 })
  const note = widenedNote(lensesData?.widenedFrom ?? '', lensesData?.window, !!lensesData?.widenedFrom)
  return (
    <section style={{ marginTop: 30 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <div style={{ width: 44, height: 44, borderRadius: 12, background: meta.bg, display: 'grid', placeItems: 'center', fontSize: 21 }}>
          {meta.icon}
        </div>
        <div style={{ flex: 1, minWidth: 200 }}>
          <h2 className="font-display" style={{ fontSize: 22, fontWeight: 700, margin: 0, color: meta.color }}>
            {meta.name}
          </h2>
          <div style={{ fontSize: 14, color: '#78716c' }}>{meta.desc} · 📍 {placeLabel}</div>
        </div>
        {withSelector && <WhenSelector data={data} />}
      </div>

      <div style={{ marginTop: 16 }}>
        {cards.length > 0 && (
          <p style={{ margin: '0 0 10px', fontSize: 13, color: '#78716c' }} data-testid="window-note">{lensRuleLine(id, note)}</p>
        )}
        {id === 'flags' && cards.length > 0 && (
          <div
            style={{
              marginBottom: 10,
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              borderRadius: 999,
              border: '1px solid #ddd6fe',
              background: '#f5f3ff',
              color: '#5b21b6',
              fontSize: 11.5,
              fontWeight: 600,
              padding: '5px 10px',
            }}
          >
            A difference between the minutes and our AI summary, not a finding about anyone.
          </div>
        )}
        {cards.length > 0 ? (
          <LensCarousel
            cards={cards}
            lens={{ id, em: meta.icon, label: meta.name, clr: meta.color }}
            unscoped={national}
          />
        ) : lensState === 'loading' ? (
          <PanelSkeleton what={`the ${meta.name} cards`} minHeight={120} />
        ) : lensState === 'error' ? (
          <div role="alert" style={{ background: '#fff', border: '1px solid #e7e5e4', borderRadius: 14, padding: '28px 16px', textAlign: 'center', color: '#78716c', fontSize: 14 }}>
            {meta.name} could not be loaded right now.{' '}
            <button type="button" onClick={() => void refetchLenses()} style={{ fontWeight: 600, color: TEAL_DARK, textDecoration: 'underline', background: 'none', border: 0, cursor: 'pointer', font: 'inherit' }}>
              Try again
            </button>
          </div>
        ) : (
          <div style={{ background: '#fff', border: '1px solid #e7e5e4', borderRadius: 14, padding: '28px 16px', textAlign: 'center', color: '#78716c', fontSize: 14 }}>
            No {meta.name} activity in {placeLabel} in any time window yet.
          </div>
        )}
      </div>
    </section>
  )
}

function lensCards(data: MeetingHighlightsData, id: 'contested' | 'flags'): LensCard[] {
  const lens = data.lensById[id]
  return lens && !lens.placeholder ? lens.cards.slice(0, 6) : []
}

/** "What's New": the most recent meetings in the place, whether or not a meeting produced a decision. */
export function WhatsNewSection({ meetings, placeLabel, national = false, title = PLAIN_NAMES.latest, moreHref, bare = false }: {
  meetings: MeetingCard[]
  placeLabel: string
  national?: boolean
  title?: string
  /** "All meetings": the page that lists them, when this is a teaser. */
  moreHref?: string
  /** Only the cards: the button over them already names the list. */
  bare?: boolean
}) {
  const whatsNewCards = meetings.map(meetingToCard)
  if (whatsNewCards.length === 0) return null
  return (
    <div className="meeting-highlights">
      <style>{CLAMPS}</style>
      <section style={{ marginTop: bare ? 0 : 30 }}>
        {!bare && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ width: 44, height: 44, borderRadius: 12, background: '#eff6ff', display: 'grid', placeItems: 'center', fontSize: 21 }}>
            🗓️
          </div>
          <div style={{ flex: 1, minWidth: 200 }}>
            <h2 className="font-display" style={{ fontSize: 22, fontWeight: 700, margin: 0, color: '#2563eb' }}>
              {title}
            </h2>
            <div style={{ fontSize: 14, color: '#78716c' }}>
              The most recent meetings, including ones not yet analyzed · 📍 {placeLabel}
            </div>
          </div>
          {moreHref && (
            <Link to={moreHref} style={{ fontSize: 15, fontWeight: 600, color: TEAL_DARK }}>
              All meetings →
            </Link>
          )}
        </div>
        )}
        <div style={{ marginTop: 16 }}>
          <LensCarousel
            cards={whatsNewCards}
            lens={{ id: 'whats-new', em: '🗓️', label: PLAIN_NAMES.latest, clr: '#2563eb' }}
            unscoped={national}
          />
        </div>
      </section>
    </div>
  )
}

/**
 * The block a place shows: What's New, then Contested and Raised Eyebrows with the shared window. When this place has
 * recent meetings but neither lens has a card, the latest meetings take their place instead of two empty boxes.
 * `quietWhenEmpty` (a page about one place) leaves the empty lens boxes out altogether.
 */
export default function MeetingHighlights({ data, placeLabel, national = false, quietWhenEmpty = false }: {
  data: MeetingHighlightsData
  placeLabel: string
  national?: boolean
  quietWhenEmpty?: boolean
}) {
  // Only treat "empty" as real once the lenses query has resolved, so we
  // don't flash the meetings fallback while the lenses are still loading.
  const lensesEmpty =
    !!data.lensesData && lensCards(data, 'contested').length === 0 && lensCards(data, 'flags').length === 0
  if (lensesEmpty && data.recentMeetings.length > 0) {
    return (
      <div className="meeting-highlights">
        <style>{CLAMPS}</style>
        <RecentMeetingsGrid data={data} placeLabel={placeLabel} />
      </div>
    )
  }
  if (lensesEmpty && quietWhenEmpty) return null
  return (
    <>
      <WhatsNewSection meetings={data.recentMeetings} placeLabel={placeLabel} national={national} />
      <div className="meeting-highlights">
        <style>{CLAMPS}</style>
        <LensSection id="contested" data={data} placeLabel={placeLabel} national={national} withSelector />
        <LensSection id="flags" data={data} placeLabel={placeLabel} national={national} withSelector={false} />
      </div>
    </>
  )
}

type HighlightTab = 'latest' | 'contested' | 'flags'

/**
 * The same three lists for home, one at a time (#4138): the latest meetings, then the disputed decisions and the meetings
 * worth a closer look when the place has any. A list with no cards has no button, so none opens on an empty box.
 */
export function MeetingHighlightsTabs({ data, placeLabel, national = false }: {
  data: MeetingHighlightsData
  placeLabel: string
  national?: boolean
}) {
  const [picked, setPicked] = useState<HighlightTab>('latest')
  const has = (id: 'contested' | 'flags') => data.lensesPending || lensCards(data, id).length > 0
  const tabs: { id: HighlightTab; label: string }[] = [
    // Nationally the list is the analysed meetings with decisions (#5343), not simply the newest ones.
    { id: 'latest', label: national ? 'Meetings with decisions' : 'Latest meetings' },
    ...(has('contested') ? [{ id: 'contested' as const, label: PLAIN_NAMES.disputed }] : []),
    ...(has('flags') ? [{ id: 'flags' as const, label: PLAIN_NAMES.closerLook }] : []),
  ]
  const shown = tabs.some((t) => t.id === picked) ? picked : 'latest'
  const latest =
    data.recentMeetings.length > 0 ? (
      <WhatsNewSection meetings={data.recentMeetings} placeLabel={placeLabel} national={national} bare />
    ) : data.recentPending ? (
      <PanelSkeleton what="the latest meetings" minHeight={420} />
    ) : (
      <p style={{ margin: '16px 0 0', fontSize: 16, color: '#44403c' }}>
        {data.recentError
          ? 'The latest meetings could not be loaded right now.'
          : national
            ? 'No meetings with analysed decisions are on file yet.'
            : `No recorded meetings for ${placeLabel} yet.`}
      </p>
    )
  return (
    <div>
      {tabs.length > 1 && (
        <div role="group" aria-label="Which meetings to show" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 14 }}>
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              aria-pressed={shown === t.id}
              onClick={() => setPicked(t.id)}
              style={{ minHeight: 44, padding: '0 18px', borderRadius: 999, border: `1px solid ${shown === t.id ? TEAL : '#a8a29e'}`, background: shown === t.id ? TEAL : '#fff', color: shown === t.id ? '#fff' : INK, font: 'inherit', fontSize: 15, fontWeight: 600, cursor: 'pointer' }}
            >
              {t.label}
            </button>
          ))}
        </div>
      )}
      {shown === 'latest' ? (
        latest
      ) : (
        <div className="meeting-highlights">
          <style>{CLAMPS}</style>
          <LensSection id={shown} data={data} placeLabel={placeLabel} national={national} withSelector />
        </div>
      )}
    </div>
  )
}
